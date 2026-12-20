"""Demo tests. Run: python3 test_translator.py"""
import io, json, sys, tempfile
from contextlib import redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from schema_mode import (
    _HOLIDAYS,
    LLMAdapter,
    build_filter_spec,
    generate_schema_spec,
    generate_seasons_spec,
    validate_flat_schema,
    validate_schema_spec,
    validate_seasons_spec,
)
from shard_memory import ShardMemory
from translator import translate, render, detect_intents, main

PASS = []
def check(name, cond):
    assert cond, name; PASS.append(name)

def fresh():
    return ShardMemory(Path(tempfile.mkdtemp()) / "shards.jsonl")

# His real prompts land in the right domain
check("charger -> vehicle", detect_intents("A Dodge Charger, but make it not a Dodge Charger. A little more like a buffalo")[0]["id"] == "vehicle-asset")
check("aura -> lighting", detect_intents("If I don't see Aura when I enter that arena I am terminating everybody's CPU")[0]["id"] == "aura-arena")
check("roll -> movement", detect_intents("I'm going to send you a video of what the roll should look like. And I do shift key. I want him to roll")[0]["id"] == "dodge-roll")
check("notification -> bugfix", detect_intents("You're still yapping and you're not fixing the notification")[0]["id"] == "bugfix-notification")
check("fish audio isn't combat", "combat-audio" not in [i["id"] for i in detect_intents("give me some audio, I want the fish to go gulp, make the water watery, pellets")])
check("multi-ask kept", len(detect_intents("Whenever you block, bonk. Whenever you kick, shpank. Swarm this mega hard. Use 128 agents")) >= 2)

# Unmatched stays honest
m = fresh(); r = translate("do the thing with the stuff over there", m)
check("unmatched labeled", r["intents"][0]["id"] == "general" and "won't pretend" in r["intents"][0]["heard"])

# The checks actually run and actually refuse
m = fresh(); r = translate("swarm everything very hard. Don't worry about the tokens.", m)
g = [x for x in r["gates"] if x["agents_asked"] == 128][0]
check("swarm_guard refuses no cap", g["swarm"]["approved"] is False)
check("boat leaky", "leaky" in g["boat"]["verdict"])
check("verbatim preserved", r["captured"]["verbatim"].startswith("swarm everything"))
r2 = translate("I want him to roll, shift key, video of what the roll should look like", fresh())
check("reference_first blocks motion w/o ref", r2["gates"][0]["reference"]["ready"] is False)
check("vocab ready", r2["gates"][0]["vocabulary"]["ready"] is True)
check("glossary applied", "roll" in r2["terms_applied"])

# Memory: run 2 recalls run 1 through the file alone
d = Path(tempfile.mkdtemp()) / "shards.jsonl"
m1 = ShardMemory(d)
translate("I'm going to send you a video of what the roll should look like. And I do shift key. I want him to roll.",
          m1, project="the knight game", when="2026-12-18T16:00:00+00:00")
del m1
m2 = ShardMemory(d)  # cold open
r = translate("Whenever you block, bonk. Whenever you kick, shpank.", m2, project="the knight game")
texts = " ".join(x["text"] for x in r["recalled"])
check("session 2 knows the roll", "bound to Shift" in texts and "webcam clip" in texts)
check("recall rides in prompt", "Standing decisions" in render(r))

# Chain integrity + tamper evidence
ok, _ = m2.verify(); check("chain intact", ok)
lines = d.read_text().splitlines()
rec = json.loads(lines[1]); rec["text"] = "edited after the fact"; lines[1] = json.dumps(rec, sort_keys=True)
d.write_text("\n".join(lines) + "\n")
ok, verdict = ShardMemory(d).verify()
check("tamper caught", not ok and "shard-0002" in verdict)

# No duplicates, deterministic
m = fresh()
a = translate("If I don't see Aura when I enter that arena", m, project="k", when="2026-12-18T16:00:00+00:00")
n = len(m); b = translate("If I don't see Aura when I enter that arena", m, project="k", when="2026-12-18T17:00:00+00:00")
check("no duplicate memory", len(m) == n and b["remembered_now"] == [])
m3, m4 = fresh(), fresh()
check("deterministic", render(translate("make the water watery, pellets sink, fish", m3, when="2026-12-18T16:00:00+00:00"))
      == render(translate("make the water watery, pellets sink, fish", m4, when="2026-12-18T16:00:00+00:00")))

# Project inference needs evidence, not a brush
m = fresh(); translate("swarm everything very hard", m)
check("weak evidence stays unnamed", translate("swarm it again", m)["project"] == "unnamed project")

# --- Schema mode (deterministic stdlib core) ---
prod = generate_schema_spec(
    "Store products with name, price, optional description, and stock status, requires API key"
)
check("schema valid", prod["validation"]["valid"] is True)
check("schema auth detected", prod["auth"]["required"] is True and prod["auth"]["header"] == "X-API-Key")
ent = prod["entities"][0]
fields_by_name = {f["name"]: f for f in ent["fields"]}
check("schema entity slug", ent["slug"] == "products")
check("schema types inferred", fields_by_name["name"]["type"] == "string"
      and fields_by_name["price"]["type"] == "number"
      and fields_by_name["stock-status"]["type"] == "boolean")
check("schema optional field", "description" not in ent["required"] and "name" in ent["required"])
check("schema crud routes", [r["operation"] for r in ent["crud_routes"]] == ["list", "create", "read", "update", "delete"])
check("schema route auth", all(r["auth_required"] for r in ent["crud_routes"]))

js = generate_schema_spec("User profiles with name, email, age, and preferences", schema_format="json-schema")
check("json-schema format valid", js["validation"]["valid"] is True and js["schema"]["$schema"].endswith("2020-12/schema"))
check("json-schema email format", js["schema"]["properties"]["email"].get("format") == "email"
      and js["schema"]["properties"]["age"]["type"] == "integer"
      and js["schema"]["properties"]["preferences"]["type"] == "object")

bad_ok, bad_errs = validate_schema_spec({"entities": [{"slug": "BAD SLUG", "fields": [{"name": "x", "type": "bogus"}], "required": ["missing"], "crud_routes": []}]})
check("schema validator rejects invalid", not bad_ok and len(bad_errs) >= 3)

# --- NouGenSeasons target ---
xmas = generate_seasons_spec("Christmas theme 14 days before and 2 days after for 2026")
check("seasons valid", xmas["validation"]["valid"] is True)
check("seasons holiday id + rule", xmas["holiday"]["id"] == "christmas" and xmas["holiday"]["rule"] == {"kind": "fixed", "month": 12, "day": 25})
check("seasons window parsed", xmas["window"] == {"lead_days": 14, "tail_days": 2})
check("seasons css tokens", all(k.startswith("--") for k in xmas["tokens"]) and "--season-accent" in xmas["tokens"])
check("seasons pack path", xmas["pack_path"] == "themes/christmas/2026/pack.json")
bad_s_ok, _ = validate_seasons_spec({"holiday": {"id": "Bad", "rule": {"kind": "nope"}}, "window": {"lead_days": -1, "tail_days": 0}, "tokens": {"bg": "#000"}})
check("seasons validator rejects invalid", not bad_s_ok)

def _wcag_contrast(hex_a, hex_b):
    def _lum(color):
        h = color.lstrip("#")
        channels = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
        lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    l1, l2 = _lum(hex_a), _lum(hex_b)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)

for _hid, _entry in _HOLIDAYS.items():
    _t = _entry["tokens"]
    for _fg_key in ("--season-fg", "--season-accent"):
        for _bg_key in ("--season-bg", "--season-surface"):
            _ratio = _wcag_contrast(_t[_fg_key], _t[_bg_key])
            check(f"seasons wcag aa {_hid} {_fg_key} on {_bg_key} ({_ratio:.2f}:1)", _ratio >= 4.5)

# --- Optional LLM adapter: discover -> probe -> generate, no hardcoded models ---
calls = []
def mock_openai_ok(method, url, headers, payload, timeout):
    calls.append((method, url, payload))
    if url.endswith("/models"):
        return {"data": [{"id": "discovered-model-a"}, {"id": "discovered-model-b"}]}
    if payload["messages"][0]["content"].startswith("Reply with OK"):
        return {"choices": [{"message": {"content": "OK"}}]}
    refined = generate_schema_spec("Store books with title, rating, published date")
    return {"choices": [{"message": {"content": json.dumps(refined)}}]}

adapter = LLMAdapter(base_url="http://localhost:11434/v1", request_fn=mock_openai_ok)
base = generate_schema_spec("Store books with title")
enhanced, meta = adapter.enhance_spec("Store books with title, rating, published date", base, target="schema")
check("llm lists then probes then generates",
      len(calls) == 3
      and calls[0][0] == "GET" and calls[0][1].endswith("/models")
      and calls[1][0] == "POST" and calls[1][2]["model"] == "discovered-model-a"
      and calls[2][0] == "POST" and calls[2][2]["model"] == "discovered-model-a")
check("llm metadata recorded", meta["used"] is True and meta["probed"] is True and meta["model"] == "discovered-model-a")
check("llm source tagged", enhanced["source"] == "llm:discovered-model-a")

# Probe failure falls back to deterministic spec without calling generate
probe_calls = []
def mock_probe_fail(method, url, headers, payload, timeout):
    probe_calls.append(url)
    if url.endswith("/models"):
        return {"data": [{"id": "configured-model"}]}
    raise RuntimeError("model unavailable")

adapter_fail = LLMAdapter(base_url="http://localhost:11434/v1", model="configured-model", request_fn=mock_probe_fail)
fallback_spec, fail_meta = adapter_fail.enhance_spec("Store books with title", base, target="schema")
check("llm probe failure falls back cleanly",
      len(probe_calls) == 2 and fail_meta["used"] is False and fail_meta["probed"] is False and fallback_spec is base)

# CLI smoke checks for --schema and --target seasons
mem_path = Path(tempfile.mkdtemp()) / "cli_shards.jsonl"
buf = io.StringIO()
with redirect_stdout(buf):
    rc1 = main(["--memory", str(mem_path), "--schema", "Manage tasks with title, due date, and completion status"])
cli_schema = json.loads(buf.getvalue())
check("cli --schema works", rc1 == 0 and cli_schema["validation"]["valid"] is True and cli_schema["entities"][0]["slug"] == "tasks")

# Newlines, including CRLF from text files, must survive CLI entity splitting.
with tempfile.TemporaryDirectory() as tmp:
    prompt_file = Path(tmp) / "schema.txt"
    prompt_file.write_bytes(b"Products with name, price\r\nOrders with total, status\r\n")
    with redirect_stdout(io.StringIO()) as output:
        multiline_rc = main(["--schema", "--no-remember", "--file", str(prompt_file)])
    multiline_schema = json.loads(output.getvalue())
check(
    "cli --schema keeps newline-delimited entities and CRUD routes",
    multiline_rc == 0
    and multiline_schema["validation"]["valid"]
    and [entity["slug"] for entity in multiline_schema["entities"]] == ["products", "orders"]
    and [
        {route["path"] for route in entity["crud_routes"]}
        for entity in multiline_schema["entities"]
    ] == [
        {"/api/products", "/api/products/{id}"},
        {"/api/orders", "/api/orders/{id}"},
    ],
)


buf2 = io.StringIO()
with redirect_stdout(buf2):
    rc2 = main(["--memory", str(mem_path), "--target", "seasons", "Halloween theme"])
cli_seasons = json.loads(buf2.getvalue())
check("cli --target seasons works", rc2 == 0 and cli_seasons["holiday"]["id"] == "halloween" and cli_seasons["validation"]["valid"] is True)
check("cli schema+seasons saved to memory", len(ShardMemory(mem_path)) == 2)

# --- (1) Query filter operators in crud_routes + build_filter_spec ---
list_route = [r for r in ent["crud_routes"] if r["operation"] == "list"][0]
qparams = list_route["query_params"]
check("crud_routes exposes string filter ops",
      all(p in qparams for p in ("name", "name_contains", "name_startsWith", "name_endsWith"))
      and "name_gt" not in qparams)
check("crud_routes exposes number filter ops",
      all(p in qparams for p in ("price", "price_gt", "price_lt", "price_gte", "price_lte"))
      and "price_contains" not in qparams)
check("crud_routes exposes boolean exact only",
      "stock-status" in qparams and "stock-status_gt" not in qparams and "stock-status_contains" not in qparams)

filt = build_filter_spec(
    "?page=2&limit=20&id=99&price_gt=10&price_lte=50&stock-status=true&name_contains=phone&unknown_gt=5&price_contains=10&name_gt=5&price_lt=abc",
    ent,
)
check("filter numeric range combined", filt.get("price") == {"gt": 10, "lte": 50})
check("filter boolean parsed", filt.get("stock-status") is True)
check("filter string contains insensitive", filt.get("name") == {"contains": "phone", "mode": "insensitive"})
check("filter drops unknown, pagination, and mismatched ops",
      set(filt.keys()) == {"price", "stock-status", "name"})

filt_str_ops = build_filter_spec(
    {"name_startsWith": "Pro", "description_endsWith": "edition", "age_gte": "21", "age_lt": "12.5", "preferences_contains": "dark"},
    js["schema"],
)
check("filter json-schema string+integer ops",
      filt_str_ops == {
          "name": {"startsWith": "Pro", "mode": "insensitive"},
          "age": {"gte": 21},
      })

# --- (2) --schema-format flat (Claudecode1 {field: type} shape) ---
flat = generate_schema_spec(
    "Store products with name, price, description, in-stock, stock count, and tags",
    schema_format="flat",
)
check("flat schema valid", flat["validation"]["valid"] is True and flat["format"] == "flat")
check("flat schema Claudecode1 shape",
      flat["schema"] == {
          "name": "string",
          "price": "number",
          "description": "string",
          "in-stock": "boolean",
          "stock-count": "number",
          "tags": "array",
      })
check("filter works on flat schema",
      build_filter_spec("price_gte=19.99&in-stock=false&name_endsWith=Max", flat)
      == {"price": {"gte": 19.99}, "in-stock": False, "name": {"endsWith": "Max", "mode": "insensitive"}})

flat_bad_ok, flat_bad_errs = validate_flat_schema({"Bad Key": "integer", "ok-key": "bogus"})
check("flat validator rejects bad keys and types", not flat_bad_ok and len(flat_bad_errs) >= 3)

buf3 = io.StringIO()
with redirect_stdout(buf3):
    rc3 = main(["--memory", str(mem_path), "--schema", "--schema-format", "flat", "--no-remember",
                "Store products with user name, price, and is active"])
cli_flat = json.loads(buf3.getvalue())
check("cli --schema-format flat works",
      rc3 == 0 and cli_flat["format"] == "flat"
      and cli_flat["schema"] == {"user-name": "string", "price": "number", "is-active": "boolean"})

# --- (3) Required rules: identity-like or explicit required/must only ---
check("non-identity fields optional by default",
      ent["required"] == ["name"]
      and fields_by_name["price"]["required"] is False
      and fields_by_name["stock-status"]["required"] is False)

req_spec = generate_schema_spec(
    "Orders with order id, optional title, required price, email must be provided, notes, and quantity (required)"
)
req_ent = req_spec["entities"][0]
req_fields = {f["name"]: f for f in req_ent["fields"]}
check("identity and explicit required/must respected",
      set(req_ent["required"]) == {"order-id", "price", "email", "quantity"}
      and req_fields["title"]["required"] is False
      and req_fields["notes"]["required"] is False)

where_req = generate_schema_spec("Products with name, price, and description where price is required")
check("where-clause required applied", set(where_req["entities"][0]["required"]) == {"name", "price"})

default_ent = generate_schema_spec("Store widgets")["entities"][0]
check("default fallback only requires identity field", default_ent["required"] == ["name"])

print(f"{len(PASS)}/{len(PASS)} pass")
