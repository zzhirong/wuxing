PYTHON ?= python3
VERSION ?= $(shell date +%Y.%m.%d.%H%M)
MIRROR ?=

.PHONY: all fetch-official build release check pending merge deploy deploy-android clean distclean

all: build

fetch-official:
	$(PYTHON) scripts/build.py --fetch-only $(if $(MIRROR),--mirror "$(MIRROR)",)

build:
	$(PYTHON) scripts/build.py --version "$(VERSION)" $(if $(MIRROR),--mirror "$(MIRROR)",)

check:
	@$(PYTHON) -c '\
from pathlib import Path; import re; \
lines = Path("dist/rime/wuxing.dict.yaml").read_text(encoding="utf-8").splitlines(); \
body = lines[lines.index("...") + 1:]; \
assert len(body) > 200000, f"unexpected count: {len(body)}"; \
bad = [l for l in body if len(l.split("\t")) != 3 or not re.fullmatch(r"[a-z]{1,5}", l.split("\t")[1])]; \
assert not bad, f"bad lines: {bad[:5]}"; \
lookup = {}; \
words = set(); \
[lookup.setdefault(l.split("\t")[1], []).append(l.split("\t")[0]) for l in body]; \
[words.add(l.split("\t")[0]) for l in body]; \
hm = lookup.get("homm"); mb = lookup.get("mubj"); jd = lookup.get("jidj"); \
yy = lookup.get("yysr"); jk = lookup.get("jkli"); uw = lookup.get("uiwua", []); \
assert hm == ["豁免"], f"homm mismatch: {hm}"; \
assert mb == ["模板"], f"mubj mismatch: {mb}"; \
assert jd == ["鸡蛋", "汲"], f"jidj mismatch: {jd}"; \
assert yy == ["运算", "贠"], f"yysr mismatch: {yy}"; \
assert jk == ["经历", "经理"], f"jkli mismatch: {jk}"; \
yv = lookup.get("yivia", []); \
assert "忙季" in words and "泳道" in words, "missing ext words from combined 3c/4c single-char shapes"; \
assert lookup.get("dsfh") == ["东方"] and lookup.get("dsfhd") == ["洞房"], "5c rescue empty-slot mismatch for 洞房"; \
assert "按键" in lookup.get("aj", []) and lookup.get("anjm") == ["案件"] and lookup.get("anjmf") == ["按键"], "2c->5c fallback mismatch for 按键"; \
assert "程度" in lookup.get("id", []) and lookup.get("igduh") == ["程度"], "2c->5c polyphonic fallback mismatch for 程度"; \
assert "传统" in lookup.get("irtsr", []), "polyphonic 2c->5c mismatch for 传统"; \
assert yv[:1] == ["一直"] and len(yv) <= 3, f"yivia mismatch: {yv}"; \
assert "调配" in lookup.get("dnpw", []) and "调配" in lookup.get("tnpw", []), "polyphonic word missing"; \
assert "𰻝" in words, "missing CJK ext char"; \
assert "事务" in uw and "事物" in uw, f"uiwua mismatch: {uw}"; \
assert "use_preset_vocabulary: false" in "\n".join(lines[:20]), "missing use_preset_vocabulary: false"; \
schema = Path("dist/rime/wuxing.schema.yaml").read_text(encoding="utf-8"); \
assert "alphabet: \"abcdefghijklmnopqrstuvwxyz\"" in schema, "speller alphabet mismatch"; \
assert "lua_translator@*wuxing_date" in schema, "missing lua_translator"; \
assert "table_translator@custom_phrase" in schema and "user_dict: wuxing_user" in schema, "missing custom_phrase"; \
assert "recognizer:" in schema, "missing recognizer preset"; \
assert "\n    - simplifier\n" not in schema, "duplicate bare simplifier"; \
assert Path("dist/rime/lua/wuxing_date.lua").exists(), "missing lua/wuxing_date.lua"; \
print(f"[CHECK OK] entries={len(body):,}, max_code_len<=5, core spot-checks passed.")'

release:
	$(PYTHON) scripts/build.py --version "$(VERSION)" --release $(if $(MIRROR),--mirror "$(MIRROR)",)
	@$(MAKE) check

pending:
	$(PYTHON) scripts/add_word.py list

merge:
	$(PYTHON) scripts/add_word.py merge
	@$(MAKE) check

deploy:
	$(PYTHON) scripts/add_word.py deploy

deploy-android:
	$(PYTHON) scripts/add_word.py deploy --android

clean:
	rm -rf dist

distclean: clean
	rm -rf official
