import datetime
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
REQUIREMENTS_FILES = ["requirements.txt", "requirements-build.txt", "requirements-dev.txt"]
CHANGELOG = ROOT / "CHANGELOG.md"
PACKAGE_INIT = ROOT / "src" / "trb_converter" / "__init__.py"

BACKTICK_RE = re.compile(r"`([^`\n]+)`")
MARKDOWN_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
SKILL_MENTION_RE = re.compile(r"\bskills?\b", re.IGNORECASE)
SKILL_NAME_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
JSONC_INSTRUCTIONS_RE = re.compile(r'"instructions"\s*:\s*\[(?P<body>.*?)\]', re.DOTALL)
GLOBAL_SKILLS = {"skill-creator", "systematic-debugging"}
NON_REPO_REFERENCES = {"gui_config.json", "path/to/file.py", "reports/", "tests/fixtures_extra/"}
GENERATED_REFERENCES = {
    "tests/fixtures/*.pdf",
    "tests/fixtures/TRB*.pdf",
    "tests/fixtures_extra/*.pdf",
}
PATH_SUFFIXES = {".md", ".py", ".toml", ".txt", ".bat", ".jsonc", ".iss", ".spec"}

VERSION_HEADING_RE = re.compile(r"^## \[(?P<version>\d+\.\d+\.\d+)\] - (?P<date>\d{4}-\d{2}-\d{2}|unreleased)$")
LEVEL_TWO_HEADING_RE = re.compile(r"^##(?!#)")
FULL_CHANGELOG_HEADING_RE = re.compile(r"^## Full Changelog\s*$", re.IGNORECASE | re.MULTILINE)
FULL_CHANGELOG_MENTION_RE = re.compile(r"full\s+changelog", re.IGNORECASE)
PACKAGE_VERSION_RE = re.compile(r'^__version__\s*=\s*"([^"]+)"', re.MULTILINE)


def changelog_versions(text):
    return [
        (match.group("version"), match.group("date"))
        for line in text.splitlines()
        if (match := VERSION_HEADING_RE.match(line))
    ]


def changelog_problems(text):
    problems = []
    versions = []
    for number, line in enumerate(text.splitlines(), 1):
        if not LEVEL_TWO_HEADING_RE.match(line):
            continue
        match = VERSION_HEADING_RE.match(line)
        if match:
            versions.append((number, match.group("version"), match.group("date")))
        elif not FULL_CHANGELOG_HEADING_RE.match(line):
            problems.append(f"line {number}: malformed heading {line!r} (expected '## [X.Y.Z] - YYYY-MM-DD')")

    if not versions:
        problems.append("no version heading found (expected '## [X.Y.Z] - YYYY-MM-DD')")

    for index, (number, _version, release_date) in enumerate(versions):
        if release_date == "unreleased":
            if index != 0:
                problems.append(f"line {number}: 'unreleased' is only allowed on the newest version heading")
            continue
        try:
            datetime.date.fromisoformat(release_date)
        except ValueError:
            problems.append(f"line {number}: invalid release date {release_date!r}")

    if FULL_CHANGELOG_MENTION_RE.search(text) and not FULL_CHANGELOG_HEADING_RE.search(text):
        problems.append("references 'Full Changelog' but has no '## Full Changelog' heading")

    return problems


def opencode_documents(root=ROOT):
    base = root / ".opencode"
    if not base.is_dir():
        return []
    return sorted(path for path in base.rglob("*") if path.is_file() and path.suffix in {".md", ".jsonc"})


def looks_like_repo_path(token):
    if "/" in token:
        return True
    return pathlib.PurePosixPath(token).suffix in PATH_SUFFIXES


def opencode_reference_problems(root=ROOT):
    problems = []
    base = root / ".opencode"
    for doc in opencode_documents(root):
        relative_doc = doc.relative_to(root)
        text = doc.read_text(encoding="utf-8")
        if doc.suffix == ".jsonc":
            for match in JSONC_INSTRUCTIONS_RE.finditer(text):
                instructions = re.findall(r'"([^"]+)"', match.group("body"))
                problems.extend(
                    f"{relative_doc}: missing instructions path {instruction!r}"
                    for instruction in instructions
                    if not (root / instruction).exists()
                )

        for number, line in enumerate(text.splitlines(), 1):
            for raw_token in BACKTICK_RE.findall(line):
                token = raw_token.strip()
                if not token or token.startswith("--") or any(ch in token for ch in "<>={} \"'$"):
                    continue
                normalized = raw_token.replace("\\", "/").strip()
                normalized = re.sub(r":\d+$", "", normalized)
                if normalized in NON_REPO_REFERENCES or normalized in GENERATED_REFERENCES:
                    continue
                if not looks_like_repo_path(normalized):
                    continue
                target = root / normalized
                if any(ch in normalized for ch in "*?["):
                    exists = any(root.glob(normalized))
                elif normalized.endswith("/"):
                    exists = target.is_dir()
                else:
                    exists = target.exists()
                if not exists:
                    problems.append(f"{relative_doc}:{number}: missing path {token!r}")

            for raw_target in MARKDOWN_LINK_RE.findall(line):
                if raw_target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                link = raw_target.split("#", 1)[0]
                if link and not (doc.parent / link).resolve().exists():
                    problems.append(f"{relative_doc}:{number}: broken markdown link {raw_target!r}")

            if SKILL_MENTION_RE.search(line):
                missing_skills = [
                    token
                    for token in BACKTICK_RE.findall(line)
                    if SKILL_NAME_RE.fullmatch(token)
                    and token not in GLOBAL_SKILLS
                    and not (base / "skills" / token / "SKILL.md").is_file()
                ]
                problems.extend(f"{relative_doc}:{number}: missing local skill {token!r}" for token in missing_skills)
    return problems


@pytest.mark.parametrize("name", REQUIREMENTS_FILES)
def test_requirements_file_is_whitespace_clean(name):
    data = (ROOT / name).read_bytes()
    for number, line in enumerate(data.splitlines(), 1):
        assert line == line.rstrip(b" \t"), f"{name}:{number}: trailing whitespace"
    assert data.endswith(b"\n"), f"{name}: file must end with a newline"


def test_changelog_structure_is_valid():
    problems = changelog_problems(CHANGELOG.read_text(encoding="utf-8"))
    assert not problems, "CHANGELOG.md is malformed:\n" + "\n".join(problems)


def test_changelog_latest_version_matches_package_version():
    versions = changelog_versions(CHANGELOG.read_text(encoding="utf-8"))
    assert versions, "CHANGELOG.md has no version heading"
    latest_version, latest_date = versions[0]
    if latest_date == "unreleased":
        pytest.skip("latest CHANGELOG heading is unreleased; version match is enforced once dated")
    match = PACKAGE_VERSION_RE.search(PACKAGE_INIT.read_text(encoding="utf-8"))
    assert match is not None, f"could not read __version__ from {PACKAGE_INIT}"
    assert latest_version == match.group(1), (
        f"latest CHANGELOG version {latest_version!r} does not match package __version__ {match.group(1)!r}"
    )


@pytest.mark.parametrize(
    "heading",
    [
        "## [0.1.0] - 2026/12/17",
        "## [0.1.0]",
        "## [0.1.0] - 2026-02-30",
        "## [v0.1.0] - 2026-12-17",
        "##[0.1.0] - 2026-12-17",
    ],
)
def test_changelog_validator_rejects_malformed_heading(heading):
    problems = changelog_problems(f"# Changelog\n\n{heading}\n")
    assert problems


def test_changelog_validator_rejects_unreleased_on_older_version():
    text = "# Changelog\n\n## [0.2.0] - 2026-12-17\n\n## [0.1.0] - unreleased\n"
    assert any("unreleased" in problem for problem in changelog_problems(text))


@pytest.mark.parametrize(
    "line",
    [
        "*see Full Changelog below*",
        "see Full Changelog",
        "**Full Changelog** below",
    ],
)
def test_changelog_validator_rejects_dangling_full_changelog_reference(line):
    text = f"# Changelog\n\n## [0.1.0] - 2026-12-17\n\n{line}\n"
    assert any("Full Changelog" in problem for problem in changelog_problems(text))


def test_changelog_validator_accepts_full_changelog_heading_when_referenced():
    text = "# Changelog\n\n## [0.1.0] - 2026-12-17\n\n*see Full Changelog below*\n\n## Full Changelog\n"
    assert not changelog_problems(text)


def test_changelog_validator_accepts_unreleased_for_newest_version():
    text = "# Changelog\n\n## [0.2.0] - unreleased\n"
    assert not changelog_problems(text)


def test_opencode_references_resolve():
    problems = opencode_reference_problems()
    assert not problems, ".opencode references missing files or skills:\n" + "\n".join(problems)


def test_opencode_reference_validator_rejects_missing_path(tmp_path):
    doc = tmp_path / ".opencode" / "commands" / "demo.md"
    doc.parent.mkdir(parents=True)
    doc.write_text("see `docs/missing.md`\n", encoding="utf-8")
    assert any("missing.md" in problem for problem in opencode_reference_problems(tmp_path))


def test_opencode_reference_validator_rejects_missing_skill(tmp_path):
    doc = tmp_path / ".opencode" / "commands" / "demo.md"
    doc.parent.mkdir(parents=True)
    doc.write_text("load skill `missing-skill`\n", encoding="utf-8")
    assert any("missing-skill" in problem for problem in opencode_reference_problems(tmp_path))


def test_opencode_reference_validator_rejects_missing_single_word_skill(tmp_path):
    doc = tmp_path / ".opencode" / "commands" / "demo.md"
    doc.parent.mkdir(parents=True)
    doc.write_text("load skill `missing`\n", encoding="utf-8")
    assert any("missing" in problem for problem in opencode_reference_problems(tmp_path))


def test_opencode_reference_validator_rejects_missing_markdown_link(tmp_path):
    doc = tmp_path / ".opencode" / "skills" / "demo" / "SKILL.md"
    doc.parent.mkdir(parents=True)
    doc.write_text("[guide](../../../docs/missing.md)\n", encoding="utf-8")
    assert any("missing.md" in problem for problem in opencode_reference_problems(tmp_path))


def test_opencode_reference_validator_accepts_global_skill_and_instructions(tmp_path):
    doc = tmp_path / ".opencode" / "commands" / "demo.md"
    doc.parent.mkdir(parents=True)
    doc.write_text("load global skill `skill-creator`\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("ok\n", encoding="utf-8")
    (tmp_path / ".opencode" / "opencode.jsonc").write_text('{"instructions": ["README.md"]}\n', encoding="utf-8")
    assert not opencode_reference_problems(tmp_path)


def test_opencode_reference_validator_rejects_missing_instruction_path(tmp_path):
    doc = tmp_path / ".opencode" / "opencode.jsonc"
    doc.parent.mkdir(parents=True)
    doc.write_text('{"instructions": ["MISSING.md"]}\n', encoding="utf-8")
    assert any("MISSING.md" in problem for problem in opencode_reference_problems(tmp_path))
