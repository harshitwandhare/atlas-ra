from atlas.memory.procedural import SkillStore


def test_skill_parse_and_match(tmp_path):
    (tmp_path / "demo.md").write_text(
        "---\nname: demo\nversion: 1.0.0\ntriggers: streamdiffusion, comfyui\n---\n# Steps\nDo X.",
        encoding="utf-8",
    )
    store = SkillStore(str(tmp_path))
    skills = store.load_all()
    assert skills[0].name == "demo" and skills[0].version == "1.0.0"
    assert store.match("Install StreamDiffusion on Windows")
    assert not store.match("write a poem")


def _write(path, text):
    path.write_bytes(text.encode("utf-8"))


def test_skill_without_front_matter_is_skipped(tmp_path):
    (tmp_path / "plain.md").write_text("# Just notes\nNo header here.", encoding="utf-8")
    assert SkillStore(str(tmp_path)).load_all() == []


def test_skill_with_unclosed_front_matter_is_skipped(tmp_path):
    (tmp_path / "broken.md").write_text("---\nname: broken\ntriggers: x\n", encoding="utf-8")
    assert SkillStore(str(tmp_path)).load_all() == []


def test_skill_defaults_name_version_and_triggers(tmp_path):
    (tmp_path / "bare.md").write_text("---\nauthor: me\n---\nBody.", encoding="utf-8")
    (skill,) = SkillStore(str(tmp_path)).load_all()
    assert skill.name == "bare"
    assert skill.version == "0.1.0"
    assert skill.triggers == []
    assert skill.body == "Body."


def test_skill_without_triggers_never_matches(tmp_path):
    (tmp_path / "bare.md").write_text("---\nname: bare\n---\nBody.", encoding="utf-8")
    assert SkillStore(str(tmp_path)).match("anything at all") == []


def test_skill_body_keeps_horizontal_rules(tmp_path):
    (tmp_path / "rules.md").write_text(
        "---\nname: rules\ntriggers: t\n---\nStep one.\n\n---\n\nStep two.",
        encoding="utf-8",
    )
    (skill,) = SkillStore(str(tmp_path)).load_all()
    assert "Step one." in skill.body and "Step two." in skill.body


def test_skill_front_matter_value_may_contain_colons(tmp_path):
    (tmp_path / "colon.md").write_text(
        "---\nname: colon\ntriggers: set up: python\n---\nBody.", encoding="utf-8"
    )
    (skill,) = SkillStore(str(tmp_path)).load_all()
    assert skill.triggers == ["set up: python"]


def test_skill_with_windows_line_endings_parses(tmp_path):
    _write(
        tmp_path / "crlf.md",
        "---\r\nname: crlf\r\nversion: 2.0.0\r\ntriggers: alpha, beta\r\n---\r\nBody.\r\n",
    )
    (skill,) = SkillStore(str(tmp_path)).load_all()
    assert (skill.name, skill.version, skill.triggers) == ("crlf", "2.0.0", ["alpha", "beta"])


def test_skills_load_in_filename_order_and_match_filters(tmp_path):
    for name, trig in (("b", "banana"), ("a", "apple")):
        (tmp_path / f"{name}.md").write_text(
            f"---\nname: {name}\ntriggers: {trig}\n---\nBody.", encoding="utf-8"
        )
    store = SkillStore(str(tmp_path))
    assert [s.name for s in store.load_all()] == ["a", "b"]
    assert [s.name for s in store.match("I like BANANA bread")] == ["b"]
