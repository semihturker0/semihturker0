"""
Kasayı kır — profil README'sindeki Mastermind oyunu.

Ziyaretçi "vault: 3A9F" başlıklı bir issue açar; vault.yml bu betiği çalıştırır:
  ● = doğru hane doğru yerde, ○ = doğru hane yanlış yerde.
PIN tahmin edilince kaydedilir ve yeni tur (yeni PIN) başlar.

PIN hiçbir yerde düz metin olarak durmaz: HMAC-SHA256(VAULT_SECRET, "vault-round-<n>")'in ilk
4 hex hanesi. VAULT_SECRET repo secret'ıdır; kaynağa ya da state.json'a bakan cevabı göremez.

Üretir:   vault/state.json, assets/vault.svg, README.md içindeki <!-- vault:... --> bloğu,
          $RUNNER_TEMP/reply.md (issue'ya yazılacak yanıt — push başarılı olunca workflow gönderir)
Kullanım: python3 .github/scripts/vault.py          (Action içinde, GITHUB_EVENT_PATH ile)
          python3 .github/scripts/vault.py --render (yalnızca SVG + README'yi yeniden üretir)

Güvenlik: issue başlığı dışarıdan gelen girdi — yalnızca regex ile 4 hex hane alınır,
başka hiçbir şeyi bir yere yazılmaz. Kullanıcı adları GitHub'da [A-Za-z0-9-] ile sınırlı,
yine de SVG'ye kaçışlanarak girer.
"""

import datetime as dt
import hashlib
import hmac
import json
import math
import os
import pathlib
import re
import sys
from collections import Counter
from html import escape
from urllib.parse import quote

REPO = os.environ.get("REPO", "semihturker0/semihturker0")
STATE = pathlib.Path("vault/state.json")
COOLDOWN = 60          # saniye, kişi başı
SHOWN = 8              # SVG'de gösterilen son tahmin sayısı

ACCENT = "#7b8cde"
MUTED = "#8b949e"
FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
W, H = 630, 320        # stats kartıyla aynı genişlik

ISSUE_BODY = ("Replace ???? in the title with 4 hex digits (0-9, A-F), e.g. `vault: 3A9F`, and submit.\n\n"
              "A bot answers in about a minute and closes the issue:\n"
              "● right digit in the right place, ○ right digit in the wrong place.")
NEW_ISSUE = (f"https://github.com/{REPO}/issues/new?title={quote('vault: ????')}"
             f"&body={quote(ISSUE_BODY)}")


# --- oyun mantığı -----------------------------------------------------------------------

def pin_for(round_: int) -> str:
    secret = os.environ["VAULT_SECRET"].encode()
    return hmac.new(secret, f"vault-round-{round_}".encode(), hashlib.sha256).hexdigest()[:4].upper()


def score(guess: str, pin: str) -> tuple[int, int]:
    exact = sum(a == b for a, b in zip(guess, pin))
    common = sum((Counter(guess) & Counter(pin)).values())
    return exact, common - exact


def parse(title: str) -> str | None:
    m = re.fullmatch(r"\s*vault\s*:\s*(?:0x)?([0-9a-fA-F]{4})\s*", title, flags=re.I)
    return m.group(1).upper() if m else None


def load() -> dict:
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {"round": 1, "guesses": [], "history": [], "last_seen": {}, "processed": []}


def play(state: dict, event: dict) -> str:
    issue = event["issue"]
    user, number = issue["user"]["login"], issue["number"]
    at = dt.datetime.fromisoformat(issue["created_at"].replace("Z", "+00:00"))
    again = f"[Try again]({NEW_ISSUE}) · [back to the profile](https://github.com/{REPO.split('/')[0]})"

    if number in state["processed"]:
        return ""
    guess = parse(issue["title"])
    if not guess:
        return ("Couldn't read a PIN from the title. Use 4 hex digits (0-9, A-F), "
                f"for example `vault: 3A9F`.\n\n{again}")

    last = state["last_seen"].get(user)
    if last:
        wait = COOLDOWN - (at - dt.datetime.fromisoformat(last)).total_seconds()
        if wait > 0:
            return f"Easy there: one guess per minute. Try again in {math.ceil(wait)} s.\n\n{again}"

    round_ = state["round"]
    pin = pin_for(round_)
    exact, near = score(guess, pin)
    n = len(state["guesses"]) + 1
    state["guesses"].append({"n": n, "guess": guess, "exact": exact, "near": near,
                             "user": user, "at": at.isoformat()})
    state["last_seen"][user] = at.isoformat()
    state["processed"] = (state["processed"] + [number])[-200:]

    if exact == 4:
        state["history"].append({"round": round_, "user": user, "guesses": n, "pin": pin, "at": at.isoformat()})
        state["round"] = round_ + 1
        state["guesses"] = []
        return (f"## Vault cracked\n\nThe PIN was `0x{pin}`. @{user} opened round {round_} on guess #{n} "
                f"and is now on the board.\n\nA new vault (round {round_ + 1}) is already locked. "
                f"[Take a shot]({NEW_ISSUE}).")

    pegs = " ".join(["●"] * exact + ["○"] * near + ["·"] * (4 - exact - near))
    return (f"`0x{guess}`  →  **{pegs}**\n\n"
            f"**{exact}** in the right place, **{near}** right digit in the wrong place. "
            f"Round {round_}, guess #{n}.\n\n{again}")


# --- görsel -----------------------------------------------------------------------------

def dial(cx: int, cy: int) -> str:
    out = [f'<g class="dial">']
    out.append(f'<circle cx="{cx}" cy="{cy}" r="84" fill="none" stroke="{MUTED}" stroke-opacity=".35" stroke-width="2"/>')
    out.append(f'<circle cx="{cx}" cy="{cy}" r="64" fill="{MUTED}" fill-opacity=".06" stroke="{MUTED}" stroke-opacity=".3"/>')
    for i in range(48):
        a = math.radians(i * 7.5 - 90)
        r1 = 70 if i % 3 else 66
        x1, y1 = cx + r1 * math.cos(a), cy + r1 * math.sin(a)
        x2, y2 = cx + 78 * math.cos(a), cy + 78 * math.sin(a)
        out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{MUTED}" '
                   f'stroke-opacity="{".7" if i % 3 == 0 else ".35"}"/>')
    for i, ch in enumerate("0123456789ABCDEF"):
        a = math.radians(i * 22.5 - 90)
        out.append(f'<text x="{cx + 50 * math.cos(a):.1f}" y="{cy + 50 * math.sin(a) + 4:.1f}" text-anchor="middle" '
                   f'font-family="{FONT}" font-size="11" fill="{MUTED}">{ch}</text>')
    out.append(f'<circle cx="{cx}" cy="{cy}" r="22" fill="none" stroke="{ACCENT}" stroke-width="2"/>')
    out.append(f'<path d="M{cx} {cy - 22}v-12" stroke="{ACCENT}" stroke-width="3" stroke-linecap="round"/>')
    out.append("</g>")
    out.append(f'<path d="M{cx - 6} {cy - 98}h12l-6 9z" fill="{ACCENT}"/>')   # sabit işaretçi
    return "".join(out)


def pegs(x: int, y: int, exact: int, near: int) -> str:
    out = []
    for i in range(4):
        px = x + i * 16
        if i < exact:
            out.append(f'<circle cx="{px}" cy="{y}" r="5" fill="{ACCENT}"/>')
        elif i < exact + near:
            out.append(f'<circle cx="{px}" cy="{y}" r="4.2" fill="none" stroke="{ACCENT}" stroke-width="1.6"/>')
        else:
            out.append(f'<circle cx="{px}" cy="{y}" r="2.2" fill="{MUTED}" fill-opacity=".45"/>')
    return "".join(out)


def build_svg(state: dict) -> tuple[str, str]:
    round_, guesses = state["round"], state["guesses"]
    t = lambda x, y, s, size=14, fill=MUTED, extra="": (
        f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" fill="{fill}" {extra}>{s}</text>')
    out = [f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="8" fill="none" stroke="{MUTED}" stroke-opacity=".35"/>',
           t(24, 36, f'Crack the vault <tspan fill="{MUTED}" font-weight="400">· round {round_}</tspan>',
             17, ACCENT, 'font-weight="700"'),
           t(W - 24, 36, "PIN 0x????", 17, ACCENT, 'text-anchor="end" font-weight="700"'),
           dial(130, 180)]

    lx = 262
    out.append(t(lx, 76, "#", 12) + t(lx + 40, 76, "guess", 12) + t(lx + 120, 76, "result", 12) + t(lx + 214, 76, "player", 12))
    out.append(f'<line x1="{lx}" y1="86" x2="{W - 24}" y2="86" stroke="{MUTED}" stroke-opacity=".25"/>')
    recent = guesses[-SHOWN:][::-1]
    if not recent:
        out.append(t(lx + (W - 24 - lx) / 2, 180, "No guesses yet. Be the first.", 14, MUTED, 'text-anchor="middle"'))
    for i, g in enumerate(recent):
        y = 108 + i * 24
        out.append(t(lx, y, g["n"], 13) + t(lx + 40, y, f'0x{g["guess"]}', 14, ACCENT, 'font-weight="700"'))
        out.append(pegs(lx + 126, y - 5, g["exact"], g["near"]))
        name = g["user"] if len(g["user"]) <= 14 else g["user"][:13] + "…"
        out.append(t(lx + 214, y, "@" + escape(name), 13))

    cracked = len(state["history"])
    out.append(f'<line x1="{lx}" y1="{H - 38}" x2="{W - 24}" y2="{H - 38}" stroke="{MUTED}" stroke-opacity=".25"/>')
    out.append(f'<circle cx="{lx + 4}" cy="{H - 19}" r="5" fill="{ACCENT}"/>' + t(lx + 14, H - 14, "right place", 12) +
               f'<circle cx="{lx + 112}" cy="{H - 19}" r="4.2" fill="none" stroke="{ACCENT}" stroke-width="1.6"/>' +
               t(lx + 122, H - 14, "wrong place", 12) +
               t(W - 24, H - 14, f'cracked: <tspan fill="{ACCENT}" font-weight="700">{cracked}</tspan>', 12, MUTED,
                 'text-anchor="end"'))

    style = (".dial{transform-origin:130px 180px;animation:turn 1.6s cubic-bezier(.3,.7,.3,1) both}"
             "@keyframes turn{0%{transform:rotate(-120deg)}60%{transform:rotate(14deg)}100%{transform:none}}"
             "@media (prefers-reduced-motion:reduce){.dial{animation:none}}")
    last = (f'; last guess 0x{guesses[-1]["guess"]} scored {guesses[-1]["exact"]} exact, '
            f'{guesses[-1]["near"]} misplaced') if guesses else ""
    plural = lambda n, one, many: f"{n} {one if n == 1 else many}"
    alt = (f"Crack the vault, round {round_}: {plural(len(guesses), 'guess', 'guesses')}{last}; "
           f"{plural(cracked, 'vault', 'vaults')} cracked")
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
           f'aria-label="{alt}">\n  <style>{style}</style>\n  ' + "\n  ".join(out) + "\n</svg>\n")
    return svg, alt


def board(state: dict) -> str:
    wins = Counter(h["user"] for h in state["history"])
    if not wins:
        return "Nobody has cracked it yet."
    top = " · ".join(f'<a href="https://github.com/{u}">@{u}</a> ×{c}' for u, c in wins.most_common(5))
    return f"Crackers: {top}"


def render(state: dict) -> None:
    svg, alt = build_svg(state)
    pathlib.Path("assets").mkdir(exist_ok=True)
    pathlib.Path("assets/vault.svg").write_text(svg, encoding="utf-8")
    v = hashlib.sha1(svg.encode()).hexdigest()[:8]
    block = ("<!-- vault:start -->\n"
             f'<img src="assets/vault.svg?v={v}" alt="{alt}">\n\n'
             f'<b><a href="{escape(NEW_ISSUE)}">Make a guess</a></b> &nbsp;·&nbsp; '
             "4 hex digits in the issue title, e.g. <code>vault: 3A9F</code>\n\n"
             f"<sub>{board(state)}</sub>\n"
             "<!-- vault:end -->")
    readme = pathlib.Path("README.md")
    text = readme.read_text(encoding="utf-8")
    readme.write_text(re.sub(r"<!-- vault:start -->.*?<!-- vault:end -->", lambda _: block, text,
                             count=1, flags=re.S), encoding="utf-8")


def main() -> None:
    state = load()
    if "--render" not in sys.argv:
        event = json.loads(pathlib.Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
        reply = play(state, event)
        pathlib.Path(os.environ.get("RUNNER_TEMP", "."), "reply.md").write_text(reply, encoding="utf-8")
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    render(state)


if __name__ == "__main__":
    main()
