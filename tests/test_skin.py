"""The static skin checker passes on the skin and does notice broken references."""
import importlib.util
import shutil
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parent.parent / "tools" / "check_skin.py"
spec = importlib.util.spec_from_file_location("check_skin", TOOL)
check_skin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_skin)


def test_skin_has_no_broken_references():
    assert check_skin.Checker(check_skin.SKIN).run() == []


@pytest.mark.parametrize("snippet, expected", [
    ("<include>HM_NoSuchPart</include>", "include 'HM_NoSuchPart'"),
    ('<include content="HM_NoSuchPart" />', "include 'HM_NoSuchPart'"),
    ("<label>$VAR[NoSuchVar]</label>", "variable 'NoSuchVar'"),
    ("<visible>$EXP[no_such_exp]</visible>", "expression 'no_such_exp'"),
    ("<label>$LOCALIZE[31999]</label>", "string 31999"),
    ("<label>31999</label>", "string 31999"),
    ("<font>no_such_font</font>", "font 'no_such_font'"),
    ("<textcolor>no_such_colour</textcolor>", "colour 'no_such_colour'"),
    ('<texture colordiffuse="no_such_colour">hm/white.png</texture>', "colour 'no_such_colour'"),
    ("<label>[COLOR no_such_colour]x[/COLOR]</label>", "colour 'no_such_colour'"),
    ("<texture>hm/no_such.png</texture>", "texture 'hm/no_such.png'"),
    ("<label>", "not well-formed"),
])
def test_checker_notices(tmp_path, snippet, expected):
    skin = tmp_path / "skin"
    shutil.copytree(check_skin.SKIN, skin)
    (skin / "xml" / "Custom_1199_Broken.xml").write_text(
        "<window><controls><control>%s</control></controls></window>" % snippet, encoding="utf-8")
    problems = check_skin.Checker(skin).run()
    assert len(problems) == 1 and expected in problems[0]
