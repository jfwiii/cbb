import pytest

from pipeline import composite as c

KP = """Rk\tTeam\tConf\tW-L\tNetRtg\tORtg\tDRtg\tAdjT\tLuck\tNetRtg\tORtg\tDRtg\tNetRtg
1\tDuke 1\tACC\t32-2\t+38.90\t128.0\t4\t89.1\t2\t65.5\t301\t+.049\t60\t+14.0\t20\t115.0\t30\t101.0\t9\t+9.0\t40
2\tMiami FL\tACC\t20-9\t-1.50\t105.0\t104\t106.5\t92\t67.5\t101\t+.009\t90\t+14.0\t20\t115.0\t30\t101.0\t9\t+9.0\t40
Rk\tTeam\tConf\tW-L\tNetRtg
"""


def test_kenpom_pasted_and_saved():
    want = {"Duke": 38.9, "Miami FL": -1.5}
    assert c.read_kenpom(KP) == want
    page = "<table>" + "".join("<tr>" + "".join(f"<td class='x'><a>{x}</a></td>" for x in ln.split("\t")) + "</tr>"
                               for ln in KP.splitlines()) + "</table>"
    assert c.read_kenpom(page) == want


def test_kenpom_shifted_columns_are_refused():
    with pytest.raises(ValueError):
        c.read_kenpom(KP.replace("+38.90", "+18.90"))


def test_massey_finds_power_by_heading():
    assert c.read_massey("Team,Record,Rat,Pwr,Off\nDuke,32-2,9.1,85.32,120.1\n") == {"Duke": 85.32}
    assert c.read_massey("Rank\tTeam\tRat\tPwr\n1\tDuke\t1 9.10\t2 85.32\n") == {"Duke": 85.32}


def test_torvik_uses_the_latest_day_not_after_the_date():
    raw = b"date,team,adjoe,adjde\n20270313,Duke,120,90\n20270314,Duke,121,90\n20270316,Duke,130,90\n"
    assert c.read_torvik(raw, "2027-03-15") == ({"Duke": 31.0}, "2027-03-14")


def test_blend_puts_sources_on_one_scale():
    site = {1: 10.0, 2: 0.0, 3: -10.0}
    same = {t: 50 + v / 2 for t, v in site.items()}             # same opinion, another scale
    out = c.blend({"massey": same}, site, {"massey": 0.5, "site": 0.5})
    assert all(abs(out[t] - site[t]) < 1e-9 for t in site)
    flipped = {1: -1.0, 2: 0.0, 3: 1.0}
    assert abs(c.blend({"kenpom": flipped}, site, {"kenpom": 0.25, "site": 0.75})[1] - 5) < 1e-9
    assert c.blend({"kenpom": {1: 1.0, 2: -1.0}}, site, {"kenpom": 0.5, "site": 0.5})[3] == -10


def test_single_file_page():
    page = ("<table><tr><th>Team</th><th>Rat</th><th>Pwr</th></tr><tr><td><a>Texas A&amp;M</a><div class=3D\"d\">"
            "<a>Southeastern</a></div></td><td>1<div>9.10</div></td><td>2<div>55.30</div></td></tr></table>")
    raw = ("From: <Saved by Blink>\r\nDate: Mon, 15 Mar 2027 02:00:00 +0000\r\nMIME-Version: 1.0\r\n"
           "Content-Type: multipart/related;\r\n\ttype=\"text/html\";\r\n\tboundary=\"B\"\r\n\r\n--B\r\n"
           "Content-Type: text/html\r\nContent-Transfer-Encoding: quoted-printable\r\n\r\n" + page +
           "\r\n--B\r\nContent-Type: text/html\r\n\r\n<p>an ad</p>\r\n--B--\r\n").encode()
    text, saved = c.load(raw)
    assert saved == "2027-03-15" and c.read_massey(text) == {"Texas A&M": 55.3}
