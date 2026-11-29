from pathlib import Path
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from package_release import included, package  # noqa: E402


def test_release_filter_excludes_runtime_artifacts():
    assert not included(Path("editor/tools/__pycache__/module.pyc"))
    assert not included(Path(".pytest_cache/v/cache/nodeids"))
    assert not included(Path(".local/translation/cache.sqlite3"))
    assert not included(Path("designdocs.config.json"))
    assert included(Path("data/source/GDD.md"))
    assert included(Path("data/GDD.html"))


def test_package_contains_runtime_docs_but_no_caches(tmp_path):
    root = Path(__file__).resolve().parents[2]
    output = tmp_path / "DesignDocs_test.zip"
    package(root, output)
    with zipfile.ZipFile(output) as archive:
        names = archive.namelist()
        assert "DesignDocs/data/GDD.html" in names
        assert "DesignDocs/data/TDD.html" in names
        assert not any("__pycache__" in name or ".pytest_cache" in name for name in names)
        assert not any(name.endswith(".pyc") for name in names)


def test_media_and_scene_sources_are_fully_used():
    import json
    import os
    import re

    root = Path(__file__).resolve().parents[2]
    markdown = "\n".join((root / f"data/source/{name}.md").read_text(encoding="utf-8") for name in ("GDD", "TDD"))
    image_refs = set(re.findall(r"!\[[^\]]*\]\(([^)]+)\)", markdown))
    media_files = {Path(os.path.relpath(p, root / "data/source")).as_posix() for p in (root / "data/res/media").rglob("*") if p.is_file()}
    assert media_files == image_refs

    scenes = list((root / "data/res/diagrams").rglob("*.json"))
    outputs = []
    for scene in scenes:
        data = json.loads(scene.read_text(encoding="utf-8"))
        output = data["output"]
        outputs.append(output)
        assert (root / output).is_file()
    assert len(outputs) == len(set(outputs))
    assert all(Path(os.path.relpath(root / output, root / "data/source")).as_posix() in image_refs for output in outputs)


def test_release_index_matches_changelog_files_and_reserved_solution_version():
    import re

    root = Path(__file__).resolve().parents[2]
    changelog = root / "changelog"
    actual = {p.name for p in changelog.glob("*.md") if p.name != "README.md"}
    index = (changelog / "README.md").read_text(encoding="utf-8")
    linked = re.findall(r"\]\((\d+\.\d+\.\d+\.md)\)", index)
    assert set(linked) == actual
    assert len(linked) == len(set(linked))
    assert not any(name.startswith("3.") for name in actual)


def test_root_starter_files_match_new_project_templates():
    root = Path(__file__).resolve().parents[2]
    pairs = [
        ("index.html", "editor/templates/project-root/index.html"),
        (".gitignore", "editor/templates/project-root/.gitignore"),
        ("Start_DesignDocs.bat", "editor/templates/project-root/Start_DesignDocs.bat"),
        ("designdocs.config.example.json", "editor/templates/project-root/designdocs.config.example.json"),
    ]
    for source, template in pairs:
        assert (root / source).read_bytes() == (root / template).read_bytes()
