#!/usr/bin/env python3
"""离线核验痛点审稿裁决及中文 Markdown 报告。仅使用 Python 3.9+ 标准库。"""

import argparse
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path
import re
import sys
import unicodedata
from urllib.parse import unquote, urlsplit, urlunsplit


WEIGHTS = {
    "freshness_2026_evidence": 0.25,
    "top_venue_significance_story": 0.30,
    "novelty_anti_scoop_boundary": 0.20,
    "falsifiability_oss_feasibility": 0.15,
    "narrative_evidence_completeness": 0.10,
}
ROLES = ("R1_2026_freshness", "R2_top_venue_significance",
         "R3_novelty_anti_scoop", "R4_feasibility_falsifiability")
VETO_SUPPORT = "VETO_NO_2026_FORMAL_SUPPORT"
VETO_SOLVED = "VETO_SOLVED_OR_SCOOPED_IN_2026"
VETO_SIGNIFICANCE = "VETO_INSUFFICIENT_TOP_VENUE_SIGNIFICANCE"
VETOES = (VETO_SUPPORT, VETO_SOLVED, VETO_SIGNIFICANCE, "VETO_DISCONNECTED_PAINPOINTS",
          "VETO_DERIVATIVE_OR_BACKBONE_SWAP", "VETO_NO_FEASIBLE_OSS_OR_COMPUTE")
READY = "READY_FOR_TOP_VENUE"
REFRAME = "NEEDS_REFRAMING_OR_EVIDENCE"
INSUFFICIENT = "INSUFFICIENT_FOR_TOP_VENUE"
TIERS = ("CCF_A_TOP_VENUE", "CCF_B_OR_DOMAIN_TOP", "NOT_READY_FOR_TOP_VENUE")
QUALIFYING_VENUE_TIERS = frozenset({"CCF-A", "CCF-B", "Top_Journal", "Domain_Top"})
NON_FORMAL = re.compile(
    r"arxiv|preprint|corr|under[\s-]+review|rolling[\s-]+review|submitted|biorxiv|medrxiv|在审|审稿中|投稿中|预印本",
    re.I,
)
NON_MAIN_TRACK = re.compile(
    r"(?<![A-Za-z])(?:workshop|workshops|findings|demo|demos|poster|posters|tutorial|tutorials|"
    r"extended[\s-]+abstract|doctoral[\s-]+consortium|challenge|companion)(?![A-Za-z])|研讨会|工作坊",
    re.I,
)
PREPRINT_HOSTS = frozenset({"arxiv.org", "biorxiv.org", "medrxiv.org"})
ARXIV_DOI_RE = re.compile(r"10\.48550/arxiv", re.I)


def norm_key(text):
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text or "").casefold()))


def formal_venue(venue):
    return isinstance(venue, str) and bool(venue.strip()) and not NON_FORMAL.search(venue)


def main_track_formal_venue(venue):
    return formal_venue(venue) and not NON_MAIN_TRACK.search(venue)


def venues_match(claimed, recorded):
    a, b = norm_key(claimed), norm_key(recorded)
    if not a or not b:
        return False
    if a == b:
        return True
    ta, tb = set(a.split()), set(b.split())
    # Allow year suffix or full proceedings name containing the venue tokens, while blocking distinct venues.
    ta_noyear = {t for t in ta if not re.fullmatch(r"\d{4}", t)}
    tb_noyear = {t for t in tb if not re.fullmatch(r"\d{4}", t)}
    return bool(ta_noyear and tb_noyear and (ta_noyear <= tb_noyear or tb_noyear <= ta_noyear))


def official_url(value):
    if not isinstance(value, str) or re.search(r'[\s<>"\\\x00-\x1f]', value):
        return False
    decoded = unquote(unquote(value))
    if ARXIV_DOI_RE.search(value) or ARXIV_DOI_RE.search(decoded):
        return False
    try:
        url = urlsplit(value)
        host = (url.hostname or "").encode("idna").decode("ascii").lower().rstrip(".")
        if url.scheme not in ("http", "https") or not host or url.username is not None:
            return False
        if url.port == 0:
            return False
        if any(host == bad or host.endswith("." + bad) for bad in PREPRINT_HOSTS):
            return False
        return ":" in host or all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?", label)
                                  for label in host.split("."))
    except ValueError:
        return False


def norm_url(value):
    raw = (value or "").strip()
    if not raw:
        return ""
    try:
        parts = urlsplit(raw)
        path = unquote(parts.path).rstrip("/")
        return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, parts.query, "")).casefold()
    except ValueError:
        return raw.rstrip("/").casefold()


def require(valid, path):
    if not valid:
        raise ValueError(f"缺失或无效的字段 {path}")


def check_keys(obj, allowed, prefix=""):
    require(isinstance(obj, dict), prefix or "verdict")
    extra = obj.keys() - set(allowed.split())
    if extra:
        raise ValueError(f"未定义的字段 {prefix}{sorted(extra)[0]}")


def field(obj, key, kind, prefix="", *, minimum=1, choices=None):
    value = obj.get(key) if isinstance(obj, dict) else None
    path = prefix + key
    require(type(value) is kind, path)
    if kind is str:
        require(len(value.strip()) >= minimum, path)
    if choices is not None:
        require(value in choices, path)
    return value


def strings(obj, key, prefix="", *, nonempty=False):
    values = field(obj, key, list, prefix)
    require((values or not nonempty) and all(isinstance(v, str) and v.strip() for v in values),
            prefix + key)
    return values


def score(obj, key, prefix="", low=1, high=10):
    value = obj.get(key) if isinstance(obj, dict) else None
    require(type(value) in (int, float) and low <= value <= high, prefix + key)


def validate_verdict(data):
    check_keys(data, "schema_version version topic reviewed_at anchor_year target_venue_tier target_venues "
               "niche_subfield_exemption painpoint_verdicts specialists dimension_scores aggregate_score "
               "hard_vetoes_triggered top_venue_sufficiency")
    schema_ver = field(data, "schema_version", str, choices=("1.6", "1.7"))
    require(re.fullmatch(r"v[1-9]\d*\.\d{4}", field(data, "version", str)), "version")
    field(data, "topic", str)
    field(data, "reviewed_at", str)
    require(2026 <= field(data, "anchor_year", int) <= 9999, "anchor_year")
    field(data, "target_venue_tier", str, choices=("CCF-A", "CCF-B_or_Domain_Top", "Top_Journal"))
    strings(data, "target_venues", nonempty=True)
    if "niche_subfield_exemption" in data:
        exemption = field(data, "niche_subfield_exemption", dict)
        check_keys(exemption, "enabled justification applicable_painpoint_ids", "niche_subfield_exemption.")
        field(exemption, "enabled", bool, "niche_subfield_exemption.")
        field(exemption, "justification", str, "niche_subfield_exemption.", minimum=0)
        if "applicable_painpoint_ids" in exemption:
            ids = strings(exemption, "applicable_painpoint_ids", "niche_subfield_exemption.")
            require(len(set(ids)) == len(ids), "niche_subfield_exemption.applicable_painpoint_ids")

    items = field(data, "painpoint_verdicts", list)
    require(items, "painpoint_verdicts")
    seen_painpoint_ids = set()
    for i, item in enumerate(items):
        path = f"painpoint_verdicts[{i}]."
        check_keys(item, "painpoint_id title one_sentence_plain_summary paper_style_explanation "
                   "supporting_2026_formal_papers supporting_prior_formal_papers still_alive_in_2026 "
                   "anti_solved_summary publishable_in_top_venue intro_hook_en intro_hook_zh "
                   "significance_rating item_decision rationale_plain", path)
        if schema_ver == "1.7" or "paper_style_explanation" in item:
            field(item, "paper_style_explanation", str, path, minimum=30)
        if "intro_hook_zh" in item:
            field(item, "intro_hook_zh", str, path, minimum=0)
        for key, minimum in (("painpoint_id", 1), ("title", 1), ("one_sentence_plain_summary", 8),
                             ("anti_solved_summary", 10), ("intro_hook_en", 15), ("rationale_plain", 10)):
            field(item, key, str, path, minimum=minimum)
        pp_id = item["painpoint_id"].strip()
        require(pp_id not in seen_painpoint_ids, path + "painpoint_id")
        seen_painpoint_ids.add(pp_id)
        for key in ("still_alive_in_2026", "publishable_in_top_venue"):
            field(item, key, bool, path)
        score(item, "significance_rating", path)
        field(item, "item_decision", str, path, choices=("KEEP_CORE", "DOWNGRADE_OR_MERGE", "DROP"))
        for key in ("supporting_2026_formal_papers", "supporting_prior_formal_papers"):
            if key == "supporting_prior_formal_papers" and key not in item:
                continue
            for j, paper in enumerate(field(item, key, list, path)):
                loc = f"{path}{key}[{j}]."
                check_keys(paper, "paper_id title year venue venue_tier official_url evidence_location", loc)
                for name in ("paper_id", "title", "venue", "official_url", "evidence_location"):
                    field(paper, name, str, loc)
                field(paper, "venue_tier", str, loc, choices=("CCF-A", "CCF-B", "Top_Journal", "Domain_Top", "Other"))
                require(1 <= field(paper, "year", int, loc) <= 9999, loc + "year")

    specialists = field(data, "specialists", list)
    require(len(specialists) == len(ROLES), "specialists")
    roles = set()
    for i, reviewer in enumerate(specialists):
        path = f"specialists[{i}]."
        check_keys(reviewer, "role summary_plain key_findings blocking_concerns", path)
        roles.add(field(reviewer, "role", str, path, choices=ROLES))
        field(reviewer, "summary_plain", str, path, minimum=10)
        strings(reviewer, "key_findings", path, nonempty=True)
        strings(reviewer, "blocking_concerns", path)
    require(roles == set(ROLES), "specialists.role")
    scores = field(data, "dimension_scores", dict)
    require(scores.keys() == WEIGHTS.keys(), "dimension_scores")
    for key in WEIGHTS:
        score(scores, key, "dimension_scores.")
    score(data, "aggregate_score", low=0, high=100)
    vetoes = strings(data, "hard_vetoes_triggered")
    require(len(set(vetoes)) == len(vetoes), "hard_vetoes_triggered")
    for veto in vetoes:
        require(veto in VETOES, "hard_vetoes_triggered")
    top = field(data, "top_venue_sufficiency", dict)
    path = "top_venue_sufficiency."
    check_keys(top, "sufficient_for_top_venue recommended_tier decision storyline_advice "
               "paper_intro_motivation_zh plain_language_verdict next_actions", path)
    field(top, "sufficient_for_top_venue", bool, path)
    field(top, "recommended_tier", str, path, choices=TIERS)
    field(top, "decision", str, path, choices=(READY, REFRAME, INSUFFICIENT))
    field(top, "storyline_advice", str, path, minimum=15)
    if schema_ver == "1.7" or "paper_intro_motivation_zh" in top:
        field(top, "paper_intro_motivation_zh", str, path, minimum=40)
    field(top, "plain_language_verdict", str, path, minimum=15)
    strings(top, "next_actions", path, nonempty=True)


def load_verdict(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    validate_verdict(data)
    return data


def load_papers(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = data.get("papers") if isinstance(data, dict) else data
    require(isinstance(rows, list), "papers")
    index = {}
    for i, row in enumerate(rows):
        require(isinstance(row, dict), f"papers[{i}]")
        pid = row.get("id") or row.get("paper_id")
        if pid is None:
            continue
        require(isinstance(pid, str) and pid.strip() and pid.strip() not in index, f"papers[{i}].id")
        index[pid.strip()] = row
    return index


def core_items(verdict):
    return [item for item in verdict["painpoint_verdicts"] if item["item_decision"] == "KEEP_CORE"]


def verify_papers(papers, year, index, painpoint, errors, exclude=None):
    """验证某条痛点的正式顶会/顶刊论文，按编号、规范化标题和官方链接三重去重。"""
    seen_ids = set(exclude["ids"]) if exclude else set()
    seen_titles = set(exclude["titles"]) if exclude else set()
    seen_urls = set(exclude["urls"]) if exclude else set()
    valid_ids, valid_titles, valid_urls = set(), set(), set()

    for paper in papers:
        pid = paper["paper_id"].strip()
        ntitle = norm_key(paper["title"])
        nurl = norm_url(paper["official_url"])
        reasons = []
        if paper["year"] != year:
            reasons.append(f"年份应为 {year}")
        if not main_track_formal_venue(paper["venue"]):
            reasons.append("非正式主会/顶刊会刊")
        if paper["venue_tier"] not in QUALIFYING_VENUE_TIERS:
            reasons.append(f"会刊档次 {paper['venue_tier']} 不属于顶会/顶刊")
        if not official_url(paper["official_url"]):
            reasons.append("official_url 无效或指向预印本/arXiv DOI")
        if pid in seen_ids or (ntitle and ntitle in seen_titles) or (nurl and nurl in seen_urls):
            reasons.append("重复论文不得重复计数")
        if index is not None:
            record = index.get(pid)
            if record is None:
                reasons.append("论文库中无此编号")
            else:
                if record.get("year") != year or not main_track_formal_venue(record.get("venue")):
                    reasons.append(f"论文库记录不是 {year} 年正式顶会/顶刊")
                rec_title = record.get("title")
                if not isinstance(rec_title, str) or not rec_title.strip() or norm_key(rec_title) != ntitle:
                    reasons.append("论文标题与论文库记录不一致或缺失")
                rec_venue = record.get("venue")
                if not isinstance(rec_venue, str) or not rec_venue.strip() or not venues_match(paper["venue"], rec_venue):
                    reasons.append("会刊名称与论文库记录不一致或缺失")
        if reasons:
            errors.append(f"{painpoint} / {pid}：" + "，".join(reasons))
        else:
            seen_ids.add(pid)
            valid_ids.add(pid)
            if ntitle:
                seen_titles.add(ntitle)
                valid_titles.add(ntitle)
            if nurl:
                seen_urls.add(nurl)
                valid_urls.add(nurl)
    return dict(ids=valid_ids, titles=valid_titles, urls=valid_urls)


def evaluate_review(verdict, papers=None, anchor_year=2026, min_2026_formal=2, strict_ccf_a=False,
                    min_core_painpoints=3, max_core_painpoints=4):
    """输入为已校验的裁决及可选的论文编号索引。"""
    if anchor_year < 2026:
        raise ValueError("anchor_year 必须 >= 2026")
    if min_2026_formal < 2:
        raise ValueError("min_2026_formal 标准门槛不得低于 2（小众方向须在 JSON 中显式举证豁免）")
    if not (3 <= min_core_painpoints <= max_core_painpoints <= 4):
        raise ValueError("核心痛点数量门槛必须锁定在 3–4 个范围内（3 <= min <= max <= 4）")

    errors = []
    vetoes = set(verdict["hard_vetoes_triggered"])
    if verdict["anchor_year"] != anchor_year:
        vetoes.add(VETO_SUPPORT)
        errors.append(f"裁决声明 anchor_year={verdict['anchor_year']} 与要求锚定年份 {anchor_year} 不一致")

    scores = verdict["dimension_scores"]
    exact_total = (
        Decimal("10") * sum(Decimal(str(w)) * Decimal(str(scores[k])) for k, w in WEIGHTS.items())
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    total = float(exact_total)
    threshold = 85.0 if strict_ccf_a else 80.0
    if abs(total - verdict["aggregate_score"]) > 0.5:
        errors.append(f"aggregate_score 声明 {verdict['aggregate_score']}，重算为 {total}")
    if total < threshold:
        errors.append(f"重算总分 {total} 低于 {threshold}")
    for key in WEIGHTS:
        if scores[key] < 7:
            errors.append(f"{key} 得分 {scores[key]} 低于 7")

    exemption = verdict.get("niche_subfield_exemption") or {}
    exemption_valid = bool(exemption.get("enabled") and len(exemption.get("justification", "").strip()) >= 10)
    exempt_ids = set(exemption.get("applicable_painpoint_ids") or []) if exemption_valid else set()
    if exemption.get("enabled") and (not exemption_valid or not exempt_ids):
        errors.append("niche_subfield_exemption 开启时须提供不少于 10 字的 justification 与非空 applicable_painpoint_ids")

    core = core_items(verdict)
    seen_core_titles = set()
    seen_core_summaries = set()
    if not core:
        vetoes.add(VETO_SIGNIFICANCE)
        errors.append("没有 KEEP_CORE 痛点")
    else:
        for item in core:
            pid = item["painpoint_id"]
            nt = norm_key(item["title"])
            ns = norm_key(item["one_sentence_plain_summary"])
            if (nt and nt in seen_core_titles) or (ns and ns in seen_core_summaries):
                vetoes.add(VETO_SIGNIFICANCE)
                errors.append(f"{pid}：与已有核心痛点标题或一句话摘要重复，禁止复制痛点凑数量")
            else:
                if nt:
                    seen_core_titles.add(nt)
                if ns:
                    seen_core_summaries.add(ns)
        if len(core) < min_core_painpoints:
            errors.append(
                f"保留核心痛点仅 {len(core)} 个，少于规定的 {min_core_painpoints}–{max_core_painpoints} 个顶会痛点数量，"
                f"请继续深挖 {anchor_year} 年正式顶会论文补足"
            )
        elif len(core) > max_core_painpoints:
            errors.append(
                f"保留核心痛点达 {len(core)} 个，超过 {min_core_painpoints}–{max_core_painpoints} 个上限，"
                "请合并同类项或降级次要痛点以防故事散架"
            )
    for item in core:
        pid = item["painpoint_id"]
        current = verify_papers(item["supporting_2026_formal_papers"], anchor_year, papers, pid, errors)
        if not current["ids"]:
            vetoes.add(VETO_SUPPORT)
        if len(current["ids"]) < min_2026_formal:
            prior = dict(ids=set(), titles=set(), urls=set())
            if pid in exempt_ids and current["ids"]:
                prior = verify_papers(item.get("supporting_prior_formal_papers", []),
                                      anchor_year - 1, papers, pid, errors, exclude=current)
            if not prior["ids"]:
                vetoes.add(VETO_SUPPORT)
                errors.append(
                    f"{pid}：有效 {anchor_year} 年正式顶会/顶刊论文 {len(current['ids'])} 篇，需 {min_2026_formal} 篇，"
                    f"也未满足该痛点的小众豁免（{anchor_year} 年和 {anchor_year - 1} 年各至少一篇正式顶会/顶刊）"
                )
        if not item["still_alive_in_2026"]:
            vetoes.add(VETO_SOLVED)
            errors.append(f"{pid}：痛点已解决或被抢先发表")
        if not item["publishable_in_top_venue"]:
            vetoes.add(VETO_SIGNIFICANCE)
            errors.append(f"{pid}：不足以支撑顶会发表")

    effective_vetoes = [v for v in VETOES if v in vetoes]
    errors.extend(f"硬否决 {v}" for v in effective_vetoes)
    top = verdict["top_venue_sufficiency"]
    if not top["sufficient_for_top_venue"]:
        errors.append("sufficient_for_top_venue 未通过")
    if top["recommended_tier"] == "NOT_READY_FOR_TOP_VENUE":
        errors.append("recommended_tier 尚未达到顶会要求")
    if top["decision"] != READY:
        errors.append(f"声明 decision 为 {top['decision']}")

    decision = READY
    if errors:
        if vetoes or total < 65 or top["decision"] == INSUFFICIENT:
            decision = INSUFFICIENT
        else:
            decision = REFRAME
    return dict(ok=not errors, anchor_year=anchor_year, core_painpoint_count=len(core),
                aggregate_score=total, threshold=threshold,
                effective_decision=decision, hard_vetoes_triggered=effective_vetoes, errors=errors)


APPENDIX = re.compile(r"^(?:[\d一二三四五六七八九十]+[、.\s]*)?(?:附录|appendix|技术对照|术语对照)\b", re.I)
HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.+)$")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})\s*([^\s]*)")
JARGON = re.compile(r"(?<![A-Za-z0-9_])(?:VETO_[A-Z0-9_]+|" + "|".join((
    READY, REFRAME, INSUFFICIENT, *TIERS, *ROLES, "KEEP_CORE", "DOWNGRADE_OR_MERGE", "DROP",
    "aggregate_score", "sufficient_for_top_venue", "top_venue_sufficiency", "painpoint_verdicts",
    "paper_style_explanation", "paper_intro_motivation_zh", "publishable_in_top_venue",
    "supporting_2026_formal_papers", "still_alive_in_2026", "anti_solved_summary",
    "hard_vetoes_triggered", "dimension_scores", "niche_subfield_exemption",
    "audit-painpoints", "audit-oss-solutions", "audit_painpoints", "audit_oss_solutions",
)) + r")(?![A-Za-z0-9_])")
MD_UNDERLINE_BOLD = re.compile(r"__(.+?)__")
PLAIN = re.compile(r"大白话|通俗|直白|人话|白话|简单来说|直观理解|意思就是")
PAPER_STYLE_CUE = re.compile(r"论文级通俗|论文通俗|论文般通俗|顶会论文.{0,8}通俗|论文引言|顶会引言|Introduction")
NEGATED_PLAIN = re.compile(
    r"(?:没|没有|缺|缺少|未|无|不含|不带|不要|不必|不提供|未提供|未附).{0,4}(?:大白话|通俗|直白|人话|白话|简单来说|直观理解|意思就是)|"
    r"(?:大白话|通俗|直白|人话|白话|简单来说|直观理解|意思就是).{0,4}(?:缺失|缺乏|不足|为空|待补|未写|未提供|没有)"
)
POSITIVE = re.compile(
    r"足以(?:支撑|支持)?(?:发表|冲击|冲刺|投|冲|发|上)?(?:一篇)?(?:目标)?(?:CCF-?[AB])?(?:顶会|顶刊)|"
    r"(?:直接|可以|同意|建议|准予|通过|予以)放行|(?:裁决|结论)[：:]放行|"
    r"(?:可以|能|够)(?:直接)?(?:投|发|上|冲)(?:一篇)?(?:CCF-?[AB])?(?:顶会|顶刊)|"
    r"建议(?:直接)?进入实验(?:阶段)?"
)
NEGATED_POS = re.compile(r"(?:不|未|无|不能|无法|拒绝|禁止|不可|不应|不建议|暂不|尚难|是否|能否|够不|可否)"
                         r"(?:再|予以|直接|认为|说|认定|判定为|可以|支持|建议|立即|算)*$")
NEGATIVE_VERDICT = re.compile(
    r"(?:暂)?不足以(?:支撑|支持)?(?:发表|冲击|冲刺|投|冲|发|上)?(?:一篇)?(?:目标)?(?:CCF-?[AB])?(?:顶会|顶刊)|"
    r"打回重挖|(?:暂不|不予|禁止|拒绝)放行|暂不够顶会|建议(?:打回)?重挖|不建议进入实验|结论[：:]不通过"
)
CONDITIONAL_PREFIX = re.compile(
    r"(?:如果|若|一旦|当|假设|假如|防止|避免|判断|回答|排查|是否|能否|够不|可否|或者|或|三选一|／|/|"
    r"未达|若判为|判为)[^。！？\n]*$"
)


def parse_markdown(text):
    headings, prose, errors = [], [], []
    fence = None
    appendix = 0
    formula_start = None
    pending = []
    body_count = 0
    for num, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if fence:
            marker, language, start, looks_json, flagged = fence
            if len(stripped) >= len(marker) and not stripped.strip(marker[0]):
                fence = None
            else:
                if language == "" and looks_json is None and stripped:
                    looks_json = bool(re.match(r'^[\[{]\s*(?:$|["{\[\d\-]|true\b|false\b|null\b)', stripped))
                is_json_fence = (language == "json") or (language == "" and bool(looks_json))
                if not appendix and is_json_fence and not flagged and num - start >= 26:
                    errors.append(f"raw_json_dump: L{start} 的 JSON 代码块超过 25 行")
                    flagged = True
                fence = (marker, language, start, looks_json, flagged)
            continue
        opening = FENCE.match(line)
        if opening:
            fence = (opening[1], opening[2].lower(), num, None, False)
            continue
        heading = HEADING.match(line)
        if heading:
            level = len(heading[1])
            if appendix and level <= appendix:
                appendix = 0
            if not appendix and APPENDIX.search(heading[2]):
                appendix = level
        if appendix or not stripped:
            continue
        if heading:
            headings.append(heading[2])
        prose.append((num, line))
        jargon_line = MD_UNDERLINE_BOLD.sub(r" \1 ", line)
        for match in JARGON.finditer(jargon_line):
            errors.append(f"internal_jargon_leak: L{num} {match[0]}")
        if heading:
            continue
        if formula_start is not None or stripped.startswith("$$"):
            delimiters = re.findall(r"(?<!\\)\$\$", stripped)
            for _ in delimiters:
                if formula_start is None:
                    formula_start = num
                else:
                    pending.append((formula_start, body_count))
                    formula_start = None
            continue
        body_count += 1
        if PLAIN.search(line) and not NEGATED_PLAIN.search(line):
            if pending:
                pending.pop()
        while pending and body_count - pending[0][1] >= 6:
            start, _ = pending.pop(0)
            errors.append(f"formula_plain_translation: L{start} 公式后六行内缺少白话解释")
    for start, _ in pending:
        errors.append(f"formula_plain_translation: L{start} 公式后缺少白话解释")
    return headings, prose, errors


def required_sections(report_type, year):
    if report_type == "review":
        return {
            "直接结论（够不够发顶会）": ("直接结论|结论|裁决|够不够|能否|是否", "顶会|顶刊"),
            f"逐条痛点 {year} 去留": (str(year), "痛点", "去留|取舍|保留|淘汰|逐条|逐项"),
            "审稿人多视角意见": ("审稿|评审", "多视角|视角|多角度|意见|四位|4 位|四个|多方"),
            "故事线或下一步建议": ("故事线|下一步|后续建议|行动建议",),
        }
    return {
        "一页纸或总览": ("一页纸|总览",),
        f"{year} 痛点与白话总结": (str(year), "痛点", "白话|通俗|人话|一句话|直白"),
        f"{year} 论文支撑与未解决反证": (str(year), "论文|支撑|证据", "反证|未解决|尚未解决|没解决|仍未解决|存活"),
        "审稿人顶会充分性评判": ("审稿|评审", "顶会|顶刊", "评判|充分|评价|裁决|判断|够不够|是否|能否|意见"),
        "开源或切入方向": ("开源|切入",),
    }


def alignment_errors(verdict, prose, papers=None, anchor_year=2026):
    errors = []
    if verdict["anchor_year"] != anchor_year:
        errors.append(f"verdict_alignment: 裁决 anchor_year={verdict['anchor_year']} 与要求锚定年份 {anchor_year} 不一致")
    text = "\n".join(line for _, line in prose)
    for item in core_items(verdict):
        pid = item["painpoint_id"].strip()
        if (item["title"].strip() not in text and
                not re.search(r"(?<![A-Za-z0-9_])" + re.escape(pid) + r"(?![A-Za-z0-9_])", text)):
            errors.append(f"verdict_alignment: 未覆盖核心痛点 {pid}（{item['title']}）")
        if papers is not None:
            paper_errs = []
            current = verify_papers(item["supporting_2026_formal_papers"], anchor_year, papers, pid, paper_errs)
            if item.get("supporting_prior_formal_papers"):
                verify_papers(item["supporting_prior_formal_papers"], anchor_year - 1, papers, pid,
                              paper_errs, exclude=current)
            for err in paper_errs:
                errors.append(f"verdict_papers_mismatch: {err}")

    sufficient = verdict["top_venue_sufficiency"]["sufficient_for_top_venue"]
    if not sufficient:
        for num, line in prose:
            compact = re.sub(r"[\s*_\x60]", "", line)
            for match in POSITIVE.finditer(compact):
                if not NEGATED_POS.search(compact[:match.start()]) and not re.match(r"[吗么？?]", compact[match.end():]):
                    errors.append(f"verdict_alignment: L{num} 放行措辞与未达标裁决矛盾（{match[0]}）")
                    break
    else:
        for num, line in prose:
            compact = re.sub(r"[\s*_\x60]", "", line)
            for match in NEGATIVE_VERDICT.finditer(compact):
                prefix = compact[:match.start()]
                suffix = compact[match.end():]
                if CONDITIONAL_PREFIX.search(prefix) or re.match(r"^(?:[吗么？?／/]|则|就|时|，则|，就|或)", suffix):
                    continue
                errors.append(f"verdict_alignment: L{num} 拒稿/否决措辞与放行裁决矛盾（{match[0]}）")
                break
    return errors


def check_report(report, report_type="auto", verdict=None, papers=None, anchor_year=2026, plain=True):
    path = Path(report)
    headings, prose, errors = parse_markdown(path.read_text(encoding="utf-8-sig"))
    if report_type == "auto":
        name = path.stem.lower()
        if "review" in name or "审稿" in name or any("逐条" in h and "去留" in h for h in headings):
            report_type = "review"
        elif "brief" in name or "手册" in name:
            report_type = "brief"
        else:
            report_type = "survey"
    if plain:
        for section, patterns in required_sections(report_type, anchor_year).items():
            if not any(all(re.search(p, h) for p in patterns) for h in headings):
                errors.append(f"required_plain_sections: 缺少「{section}」")
        body_lines = [line.strip() for _, line in prose if not HEADING.match(line)]
        has_paper_prose = any(
            len(re.sub(r"\s+", "", line)) >= 18 and PAPER_STYLE_CUE.search(line)
            for line in body_lines
        )
        if not has_paper_prose:
            errors.append("paper_style_explanation_missing: 正文（非标题）缺少实质性的论文级通俗解释或顶会引言动机串联段落")
        if verdict is not None:
            substantive_chars = sum(len(re.sub(r"\s+", "", line)) for line in body_lines)
            if substantive_chars < 60:
                errors.append("paper_style_explanation_missing: 正文实质性解释内容过短，不能仅靠标题和编号过检")
    else:
        errors = []
    if verdict is not None:
        errors.extend(alignment_errors(verdict, prose, papers=papers, anchor_year=anchor_year))
    return dict(ok=not errors, report=str(path), report_type=report_type, errors=errors)


def core_count_arg(value):
    result = int(value)
    if result not in (3, 4):
        raise argparse.ArgumentTypeError("核心痛点数量门槛必须为 3 或 4（严格锁定 3–4 个核心痛点）")
    return result


def min_formal_arg(value):
    result = int(value)
    if result < 2:
        raise argparse.ArgumentTypeError("--min-2026-formal 标准门槛不得低于 2（小众方向须在 JSON 中显式举证豁免）")
    return result


def anchor_year_arg(value):
    result = int(value)
    if not 2026 <= result <= 9999:
        raise argparse.ArgumentTypeError("--anchor-year 必须为 2026–9999 的年份")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    review = commands.add_parser("evaluate-review")
    review.add_argument("--verdict", type=Path, required=True)
    review.add_argument("--anchor-year", type=anchor_year_arg, default=2026)
    review.add_argument("--min-2026-formal", type=min_formal_arg, default=2)
    review.add_argument("--min-core-painpoints", type=core_count_arg, default=3)
    review.add_argument("--max-core-painpoints", type=core_count_arg, default=4)
    review.add_argument("--strict-ccf-a", action="store_true")
    report = commands.add_parser("check-report")
    report.add_argument("--report", type=Path, required=True)
    report.add_argument("--report-type", choices=("auto", "survey", "brief", "review"), default="auto")
    report.add_argument("--verdict", type=Path)
    report.add_argument("--anchor-year", type=anchor_year_arg, default=2026)
    for sub in (review, report):
        sub.add_argument("--papers-json", type=Path)
        sub.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        verdict = load_verdict(args.verdict) if args.verdict else None
        papers = load_papers(args.papers_json) if args.papers_json else None
        if args.command == "evaluate-review":
            result = evaluate_review(
                verdict, papers, args.anchor_year, args.min_2026_formal, args.strict_ccf_a,
                min_core_painpoints=args.min_core_painpoints,
                max_core_painpoints=args.max_core_painpoints,
            )
        else:
            result = check_report(args.report, args.report_type, verdict, papers=papers, anchor_year=args.anchor_year)
        code = 0 if result["ok"] else 1
    except (OSError, ValueError) as exc:
        result = dict(ok=False, errors=[str(exc)])
        code = 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("[PASS]" if result["ok"] else "[FAIL]", result.get("effective_decision", args.command))
        for error in result["errors"]:
            print(f"  - {error}")
    return code


if __name__ == "__main__":
    sys.exit(main())
