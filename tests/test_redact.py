import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest

from helpers import GITHUB, HEX64, RAND, WORDS, run

import redact as R


class TextMode(unittest.TestCase):
    def hidden(self, text, *secrets, found=True):
        out = R.redact(text)
        for s in secrets:
            self.assertNotIn(s, out, text)
        if found:
            self.assertTrue(R.find_secrets(text), text)
        return out

    def test_quoted_values_are_taken_whole(self):
        self.hidden(f'password = "{RAND} tail words"', RAND, "tail", "words")
        self.hidden(f"""password = "{RAND}'tail9" """, RAND, "tail9")
        self.hidden(f"""password = '{RAND}"tail9' """, RAND, "tail9")
        self.hidden(f'mnemonic = "{WORDS}"', "winner", "yellow")

    def test_slash_is_not_a_path(self):
        v = "wJalr9XUtnFEMI/K7MDENG" + "bPxRfiCYzzKEY12345"
        self.hidden(f"AWS_SECRET_ACCESS_KEY={v}", v, "K7MDENG")

    def test_url_credentials(self):
        self.hidden(f"postgresql://app:{RAND}@db/x", RAND)

    def test_short_secret_has_no_digest_or_prefix(self):
        out = R.redact('password = "4821"')
        self.assertNotIn("sha256", out)
        self.assertNotIn("4821", out)

    def test_bare_hex_key(self):
        self.hidden(HEX64, HEX64, found=False)

    def test_typed_declarations(self):
        self.hidden(f'let apiKey: String = "{RAND}"', RAND)
        self.hidden(f'val token: String? = "{RAND}"', RAND)

    def test_xml_and_plist(self):
        for t in (f"<AndroidSigningStorePass>{RAND}</AndroidSigningStorePass>", f'<string name="api_key">{RAND}</string>',
                  f'<add key="ClientSecret" value="{RAND}"/>', f"<key>API_KEY</key>\n<string>{RAND}</string>"):
            self.hidden(t, RAND)
        self.hidden(f"""<add key="ClientSecret" value="{RAND}'tail9x"/>""", RAND, "tail9x")
        self.hidden(f"""<add key='ClientSecret' value='{RAND}"tail9x'/>""", RAND, "tail9x")

    def test_removed_diff_lines(self):
        for prefix in ("-", "+", "--", " -", "- "):
            for v in (GITHUB, HEX64):
                self.hidden(f"x\n{prefix}{v}\ny", v, found=False)

    def test_part_of_a_key_block(self):
        body = (RAND * 3)[:64]
        self.hidden(body, body, found=False)
        self.assertEqual(R.redact("-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----\nx").count("\n"), 3)

    def test_prose_is_left_alone(self):
        for t in ("GET /config?token= (onboarding.controller.ts:82 -> infra-config.service.ts:603)",
                  "`GET /c?token=` makes `'' === ''` true", "redirect + '?access_token=...&refresh_token=...'",
                  "config?token=<recovery token> records", "the token: src/auth/token.ts:12"):
            self.assertEqual(R.find_secrets(t), [], t)
            self.assertEqual(R.redact(t), t)

    def test_secret_after_an_empty_parameter(self):
        self.hidden(f"?token= password={RAND}", RAND)
        self.hidden(f"?access_token=...&refresh_token={RAND}", RAND)


class StrictMode(unittest.TestCase):
    """The promise: in a secret-bearing file no value is shown, whatever the syntax."""

    def check(self, name, text, *secrets, keys=()):
        out = R.redact_input(text, name)
        for s in secrets:
            self.assertNotIn(s, out, out)
        for k in keys:
            self.assertIn(k, out)
        return out

    def test_file_names(self):
        for n in (".env", "a/.env.production", "google-services.json", "GoogleService-Info.plist", "x/service-account.json",
                  "keystore.properties", "prod.tfvars", ".npmrc", "credentials", "secrets.yml", "id_rsa", "a.pem", "b.jks", ".env.bak",
                  "client_secret_1.json", "db-credentials.json"):
            self.assertTrue(R.is_secret_file(n), n)
        for n in ("secrets.ts", "credential_service.py", "README.md", "package.json", "src/token.go", "environment.ts"):
            self.assertFalse(R.is_secret_file(n), n)

    def test_env(self):
        out = self.check(".env", "# was hunter1\nexport DB_PASS=hunter2\nPIN=4821\nX='a b' # swordfish\nDEBUG=true\nURL=${BASE}\n"
                         "free text opensesame\nLONG=abc\\\n  defsecret\n", "hunter1", "hunter2", "4821", "a b", "swordfish",
                         "opensesame", "defsecret", keys=("DB_PASS=", "PIN=", "DEBUG=true", "URL=${BASE}"))
        self.assertEqual(len(out.splitlines()), 9)

    def test_values_over_several_lines(self):
        self.check(".env", 'K="-----BEGIN\nMIIEfoo: bar\nxY3zQ==\nend"\nNEXT=zzz9\n', "MIIEfoo", "bar", "xY3zQ", "zzz9", keys=("NEXT=",))
        self.check("secrets.yaml", "api_key: |\n  one1\n  k2: v2\npassword: >-\n  two2\nDB_HOST: d3\n", "one1", "k2", "v2", "two2", "d3", keys=("api_key: |", "DB_HOST: "))
        self.check(".env", "K=\nMIIEowIBAAKCAQEA7\nxY3zQ==\n", "MIIEow", "xY3zQ")

    def test_json(self):
        sa = {"type": "service_account", "private_key": "line1\\nline2", "nested": {"list": ["p4ss", 4821]}}
        for text in (json.dumps(sa), json.dumps(sa, indent=2)):
            self.check("service-account.json", text, "line1", "p4ss", "4821", keys=("private_key", "nested"))

    def test_xml(self):
        self.check("GoogleService-Info.plist", '<dict>\n<key>API_KEY</key>\n<string>pw1</string>\n<string>\npw2\n</string>\n'
                   '<add key="Db" value="pw3"/>\n', "pw1", "pw2", "pw3", keys=("API_KEY", "Db"))

    def test_key_material_shows_nothing(self):
        self.assertIn("not shown", self.check("a/server.key", "abcdef\nghijkl\n", "abcdef", "ghijkl"))

    def test_other_formats_fail_closed(self):
        self.check(".netrc", "machine h login bob password pw1\n", "pw1", "bob")
        self.check(".npmrc", f"//r.example/:_authToken={RAND}\n", RAND)
        self.check(".git-credentials", "https://bob:pw1@host\n", "pw1")

    def test_stream_without_a_name(self):
        self.assertNotIn("hunter2", R.redact_input("A_B=hunter2\nC_D=x\n"))

    def test_diff_takes_the_mode_of_each_file(self):
        d = ("commit 1\n\n    msg\n\ndiff --git a/.env b/.env\n--- a/.env\n+++ b/.env\n@@ -1,3 +1,2 @@ CTX=ctxpw\n-PIN=4821\n+PIN=9317\n"
             " free opensesame\n--- dashes\ndiff --git a/a.js b/a.js\n--- a/a.js\n+++ b/a.js\n@@ -1 +1 @@\n-const a = 1\n+const a = 2\n")
        out = R.redact_input(d)
        for s in ("ctxpw", "4821", "9317", "opensesame", "dashes"):
            self.assertNotIn(s, out)
        for s in ("-PIN=", "+PIN=", "+const a = 2", "    msg"):
            self.assertIn(s, out)
        self.assertIn("PIN=4821", R.redact_input(d.replace(".env", "b.js")).replace('"', ""))  # text mode: PIN names no secret

    def test_colour_codes(self):
        self.assertNotIn("4821", R.redact_input("\x1b[1mdiff --git a/.env b/.env\x1b[m\n\x1b[36m@@ -1 +0,0 @@\x1b[m\n\x1b[31m-PIN=4821\x1b[m\n"))

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, ".env")
            with open(p, "w") as f:
                f.write('A="x\ny1secret\nz"\nB=pw2\n')
            r = run("redact.py", "--lines", "2,2", p)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(len(r.stdout.splitlines()), 1)
            self.assertNotIn("y1secret", r.stdout)
            r = run("redact.py", "--name", "x/.env", stdin="PIN=4821\n")
            self.assertNotIn("4821", r.stdout)
            r = run("redact.py", "--strict", stdin="anything 4821\n")
            self.assertNotIn("4821", r.stdout)


class Attacks(unittest.TestCase):
    """Inputs an independent attack on the scripts got values out of; PW is never known to a pattern by its shape."""

    PW = "hunter2"

    def strict(self, name, *texts):
        for t in texts:
            out = R.redact_input(t, name)
            for s in ("hunter", "tail9", "4821", "9317"):
                self.assertNotIn(s, out, (t, out))

    def test_xml(self):
        self.strict("secrets.xml", "<password><![CDATA[hunter2pw]]></password>", "<s name='a'>x</s> <!-- old hunter2pw -->",
                    '<!DOCTYPE x [<!ENTITY pw "hunter2pw">]>\n<x/>', '<add key="P" value="hunter2>tail99" />', "<key>hunter2pw</key>",
                    '<service host="h" key="hunter2pw"/>', '<a b="hunter2', "<a\n pin='4821'\n>hunter2\nhunter3\n</a>")
        self.strict("Info-credentials.plist", "<plist>\n<data>\nhunter2+abc==\n</data></plist>")

    def test_diff_formats(self):
        head = "diff --git a/.env b/.env\n--- a/.env\n+++ b/.env\n"
        self.strict(None, head + "@@ -1,2 +1,2 @@\n[-PIN=9317-]{+PIN=4821+}\nDB_PASS=hunter2\n", head + "@@ -1,2 +1,2 @@\n PIN=\n-4821\n+9317\n~\nDB_PASS=hunter2\n~\n",
                    head + "@@ -0,0 +1 @@\n+A=1\rPIN=4821\rDB_PASS=hunter2\n", head + "@@ -0,0 +1,2 @@\n+A=1\x85x\n+PIN=4821\n",
                    "--- a/x.js\n+++ b/x.js\n@@ -1 +1 @@\n-a\n+b\n--- a/.env\n+++ b/.env\n@@ -1 +1 @@\n-PIN=4821\n+PIN=9317\n",
                    "diff -r a/.env b/.env\n1c1\n< PIN=4821\n---\n> PIN=9317\n", "*** a/.env\tx\n--- b/.env\tx\n***************\n*** 1 ****\n! PIN=4821\n--- 1 ----\n! PIN=9317\n",
                    "diff --git a/id_rsa b/id_rsa\n--- a/id_rsa\n+++ b/id_rsa\n@@ -1,2 +0,0 @@\n-hunter2=\n-A_B=tail9\n",
                    head + '@@ -1,2 +1,2 @@\n-K="abc\n+K="def\n-hunter2=x"\n+tail9=x"\n')
        with self.assertRaises(R.Refused):
            R.redact_input("* commit " + "a" * 40 + "\n| diff --git a/.env b/.env\n| @@ -1 +1 @@\n| -PIN=9317\n")

    def test_diff_like_lines_in_a_secret_file(self):
        self.strict(".env", "PIN=4821\nDB_PASS=hunter2\ndiff --git a b\nX=tail9\n", "PIN=4821\n@@ -1 x\n", "diff --git a b\nPIN=4821\n", "--- a\nhunter2\n@@ -1 +1 @@\n-hunter2\nhunter3\n")

    def test_values_that_look_like_names(self):
        self.strict(".env", "DB_PASS=$hunter2\nB=hunter2==\n", "K=\nhunter2=\n")
        self.strict("secrets.yaml", "p:\n  [hunter2]\n", "- |\n  hunter2: x\n", "api_key: !!binary |\n  hunter2=\n", "pass: 'it''s\n  hunter2: x'\n",
                    "pass: first\n  hunter2: x\n", "d41d8cd98f00b204e9800998ecf8427e: bob\npins: [4821,9317,1234567,88888]\n")
        self.strict("secrets.toml", 'a = """\nhunter2 = 1\n[hunter3]\n"""\n')
        self.strict("prod.tfvars", "k = <<EOF\nhunter2 = 1\nEOF\n")
        self.strict("key.properties", "password hunter2\\\ntail9=9x\n")
        self.strict("credentials.json", '{"pins": [4821,9317,1234567,88888], "p": "$hunter2"}')

    def test_more_file_names(self):
        for n in ("prod.env.local", "application.env.production", "/home/x/.kube/config", ".npmrc.local", ".dev.vars", ".flaskenv", ".vault_pass",
                  "passwords.txt", "token.json", "id.json", "wallet.json", "local.settings.json", ".htpasswd.prod"):
            self.assertTrue(R.is_secret_file(n), n)
        for n in ("vite.env.d.ts", "config/config", "valid.json", "token.sol"):
            self.assertFalse(R.is_secret_file(n), n)

    def test_text_syntax(self):
        code = {"a.js": ['config["password"] = "%s"', 'const s = process.env.JWT_SECRET || "%s"', 'const s = process.env.JWT_SECRET ?? "%s"', 'db.setPassword("%s")', "x.password('%s')",
                         '// password: %s', "const j = '{\\\"password\\\": \\\"%s\\\"}'", 'const j = "{\\"password\\": \\"%s\\"}"'],
                "a.php": ["$db['password'] = '%s';", "define('DB_PASSWORD', '%s');"],
                "a.go": ['password := "%s"', 'const dbPassword string = "%s"'], "a.rs": ['const DB_PASSWORD: &str = "%s";'],
                "a.py": ['os.environ.get("SECRET_KEY", "%s")', 'PASSWORD = b"%s"', 'password = r"%s"', 'password = """%s"""'], "a.cs": ['string password = @"%s";'],
                "a.c": ['char password[] = "%s";'], "a.sql": ["CREATE USER x IDENTIFIED BY '%s'"],
                "main.tf": ['variable "db_password" {\n  type = string\n  default = "%s"\n}'],
                "Dockerfile": ["ENV DB_PASSWORD %s", "RUN x --password %s", "RUN x --db-password=%s"],
                "d.yaml": ["DB_PASS: %s", 'pass: "%s"', "- name: DB_PASSWORD\n  value: %s", "password: >-\n  %s\n", "passphrase: correct %s battery", "DB_PASSWORD: a{%s", "client-key-data: %s"],
                "t.json": ['{"name":"DB_PASSWORD","value":"%s"}'], "x.ini": ["PASSWORD=Summer)%s", "PASSWORD: Summ,er}%s"],
                "c.xml": ["<password><![CDATA[%s]]></password>"], "u.txt": ["redis://:%s@h", "postgres://u:a/b%s@h/db", "postgres://u:a@%s@h/db"]}
        for name, forms in code.items():
            for f in forms:
                for v in (self.PW, RAND):
                    out = R.redact(f % v, name)
                    self.assertNotIn(v, out, (name, f, out))

    def test_key_formats(self):
        for t in ("[" + ",".join(["17"] * 64) + "]", f'fromPhrase("{WORDS}")', 'decode("' + (RAND.replace("0", "1") * 4)[:88] + '")', "suiprivkey1" + "q" * 55, "S" + "ABCDEFG2345" * 5):
            self.assertIn("redacted", R.redact(t, "a.ts"), t)
        self.assertNotIn(RAND, R.redact(f"+<key>ApiSecret</key>\n+<string>{RAND}</string>"))

    def test_code_stays_readable(self):
        for name, t in (("a.ts", "type A = { token: string; password: string }"), ("a.ts", "const token = await getToken(req)"), ("a.rs", "use auth::github::Token; Token::id()"),
                        ("a.py", "token = jwt.encode(payload, settings.SECRET_KEY)"), ("a.java", "String syspassword = sysUser.getPassword();"), ("a.yaml", "auth:\n  enabled: true\n"),
                        ("a.yaml", "credentials:\n  username: admin\n"), ("a.sol", "bytes32 constant TYPEHASH = 0x" + HEX64 + ";"), ("a.ts", 'import { token } from "./auth/token"'),
                        ("a.ts", 'jwt.sign(x, secret, { algorithm: "HS256" })'), ("a.ts", 'throw new Error("password is required")')):
            self.assertEqual(R.redact(t, name), t)

    def test_prose_false_positives(self):
        for t in ("token = IERC20(tokenAddress)", 'token = crypto.randomBytes(32).toString("hex")', "seed = uint256(keccak256(abi.encode(x1)))", "auth: OAuth2PasswordBearer(tokenUrl)",
                  "token: loginWithOAuth2Provider(request)", "apiKey: response.data.user.apiKeyV2.value", "mongodb://user:pass@localhost", "storage key 0x" + HEX64, "public key: " + HEX64,
                  "cache key " + HEX64, "the token's balance (QueryLDF.sol:85-92), then total1Liquidity2AndTheRest9's", "`Token` files are private (`mcp-auth-config.ts:96,167,201`)",
                  "password guessing and preview | `apps/mobile/app/use-editor-events.tsx:658-668,714-717`"):
            self.assertEqual(R.find_secrets(t), [], t)
        for t in (f"DB_PASS={RAND}", f"- name: DB_PASSWORD\n  value: {RAND}", "private key: " + HEX64):
            self.assertTrue(R.find_secrets(t), t)
        self.assertNotIn(RAND, R.redact(f"DB_PASS: {RAND} see SEC-002", "prose"))

    def test_speed(self):
        import time
        for t in ("M0 0" + "l1.2-3.4c-5.6.7-8.9" * 2500, "ab0-ab1-ab2-" * 4000, '<item name="token_0" ' * 1500, "a" * 60000, "token" * 8000, "x:" * 20000, '"' * 20000, "password(" * 4000, "http://a:" * 4000):
            for n in ("a.svg", "a.ts"):
                start = time.time()
                R.redact(t, n)
                R.find_secrets(t)
                self.assertLess(time.time() - start, 5, t[:20])

    def test_deep_json(self):
        r = run("redact.py", "--strict", stdin='{"a":' + "[" * 200000)
        self.assertNotIn("Traceback", r.stderr)


class SecondRound(unittest.TestCase):
    def strict(self, name, *texts):
        for t in texts:
            out = R.redact_input(t, name)
            for s in ("hunter", "4821", "5501", "6602"):
                self.assertNotIn(s, out, (t, out))

    def test_hunks_whose_counts_do_not_add_up(self):
        self.strict(None, "diff --cc .env\n--- a/.env\n+++ b/.env\n@@@ -1,4 -1,4 +1,1 @@@\n  A=1\n- PIN=1\n- CODE=1\n- ROOM=1\n -PIN=4821\n -CODE=5501\n -ROOM=6602\n",
                    "diff --git a/.env b/.env\n--- a/.env\n+++ b/.env\n@@ -1,3 +1,3 @@\n URL=one \n-two\n+TWO\n three \n-x\n+X\n~\n PIN=4821\n~\n CODE=5501\n~\n")
        out = R.redact_input("diff --git a/.env b/.env\n--- a/.env\n+++ b/.env\n@@ -1 +1 @@\n-A=4821\n+A=2\n--- a/x.js\n+++ b/x.js\n@@ -1 +1 @@\n-const a = 1\n+const b = 1\n")
        self.assertIn("+const b = 1", out)

    def test_names(self):
        for n in (".env-prod", ".env_prod", ".envs", ".env-cmdrc", ".env~", ".envrc~", ".env.js", "env-prod", "credentials-prod", ".secrets.baseline", "secrets.yaml.dec",
                  "private_key.txt", "x-firebase-adminsdk-1.json", "settings.xml", ".s3cfg", "ExportOptions.plist"):
            self.assertTrue(R.is_secret_file(n), n)
        for n in ("environment.ts", "envoy.yaml", "settings.py", "monkey.txt"):
            self.assertFalse(R.is_secret_file(n), n)

    def test_hex_keys_in_code(self):
        for t in ('accounts: ["0x%s"]', 'new ethers.Wallet("0x%s", provider)', "vm.startBroadcast(0x%s);", 'Account.from_key("%s")', 'const PK = "0x%s"', 'hex!("%s")'):
            self.assertNotIn(HEX64, R.redact(t % HEX64, "a.ts"), t)
        for t in ("bytes32 constant SLOT = 0x%s;", "// commit %s", 'expect(txHash).toBe("0x%s")'):
            self.assertIn(HEX64, R.redact(t % HEX64, "a.sol"), t)

    def test_settings_have_no_expressions(self):
        for v in ("new-Pa55word9", "Passw0rd(x9z", "Tiger.Lion.Bear", "if-93kd02", "Hunter[22]x", "Qwerty<1234", '"/Hunter22/x"'):
            self.assertNotIn(v.strip('"'), R.redact(f"DB_PASSWORD: {v}", "a.yaml"))
        self.assertIn("/run/secrets/db_password", R.redact("DB_PASSWORD_FILE: /run/secrets/db_password\npassword: /run/secrets/db_password", "a.yaml"))

    def test_env_text_inside_code(self):
        for t in ("const env = `\nDB_PASSWORD=Summer2024x\n`", 'exec("psql DB_PASSWORD=Summer2024x -h x")', 'SECRET_KEY = os.environ.get("SECRET_KEY", "Summer2024x")', 'passwords = ["Summer2024x"]'):
            self.assertNotIn("Summer2024x", R.redact(t, "a.py"), t)

    def test_files_that_begin_like_a_diff(self):
        self.strict("secrets.yml", "--- # old pw hunter2\na: 1\nDate: 5501\n")
        self.strict(".env", "Index: hunter2\nX=1\n", "diff --git a/x b/x\nAuthor: hunter2\nrename hunter3\nindex hunter4\n", "--- hunter2\n+++ hunter3\n")

    def test_values_opened_anywhere(self):
        self.strict("secrets.toml", 'a = [\n"""\nfoo-hunter2 = x\n"""\n]\n')
        self.strict("a.tfvars", "k = base64encode(<<EOF\nfoo-hunter2 = x\nEOF\n)\n")
        self.strict("secrets.yaml", '- "line1\n  foo-hunter2: x"\n', "pass: 'a\n  it''s\n  foo-hunter2: x'\n")
        self.strict(".env", 'export A=1 B="x\nfoo-hunter2=x"\n')
        self.strict("secrets.xml", '<?xml version="1.0" pw="hunter2"?>')
        self.strict("secrets.json", '{"https://bob:hunterpw@host.io": 1}')
        self.assertIn("NEXT_KEY=", R.redact_input('# don\'t\nA="x" # it\'s\nNEXT_KEY=1\n', ".env"))

    def test_every_masking_rule_also_detects(self):
        for t in ("run it with --password %s", "ENV DB_PASSWORD %s", "CREATE USER x IDENTIFIED BY '%s'", "password: |\n  %s\n", "api_key: >-\n  %s\nnext: 1\n"):
            found = R.find_secrets(t % RAND)
            self.assertTrue(found, t)
            self.assertNotIn(RAND, str(found))
        for t in ("pass --password <value> on the command line", "the --token option reads src/auth/token.ts", "password: |\n  see the vault\n"):
            self.assertEqual(R.find_secrets(t), [], t)

    def test_public_values_in_prose(self):
        b58 = "TokenkegQfeZyiNwAJbNbGKPFXCwuBvf9Ss623VQ5DA"
        for t in ('token = "0x1f9840a85d5aF5bf1D1762F925BDADdC4201F984"', "token: " + b58, "auth: G" + "A5ZSEJYB3" * 6 + "A", 'SEED: "position-v2-ab12cd34"', "sig = 0x" + HEX64,
                  "secret: arn:aws:secretsmanager:eu-1:123456789012:secret:x-AbC123"):
            self.assertEqual(R.find_secrets(t), [], t)

    def test_long_lines(self):
        import time
        for t in (" " * 90000, "a1" * 45000, "+" * 90000, "x=" * 45000):
            start = time.time()
            R.redact(t, "a.js")
            self.assertLess(time.time() - start, 5, t[:5])


class Gitleaks(unittest.TestCase):
    """The contract with gitleaks, against a stand-in; the real one when it is installed."""

    def fake(self, body):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        p = os.path.join(d, "gitleaks")
        with open(p, "w") as f:
            f.write("#!/bin/sh\n" + body)
        os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)
        return {**os.environ, "PATH": d + os.pathsep + "/usr/bin:/bin"}

    def test_hits_are_masked(self):
        env = self.fake("cat >/dev/null\necho '[{\"RuleID\":\"r\",\"Secret\":\"odd-format-value\"}]'\n")
        r = run("redact.py", "--name", "a.js", stdin="x odd-format-value y\n", env=env)
        self.assertNotIn("odd-format-value", r.stdout)
        self.assertEqual(r.stderr, "")

    def test_failure_is_said_and_patterns_still_apply(self):
        r = run("redact.py", "--name", "a.js", stdin=f'password = "{RAND}"\n', env=self.fake("exit 1\n"))
        self.assertIn("gitleaks did not run", r.stderr)
        self.assertNotIn(RAND, r.stdout)

    @unittest.skipUnless(shutil.which("gitleaks"), "gitleaks is not installed")
    def test_project_settings_are_ignored(self):
        token = "glp" + "tt-" + "a1b2c3d4e5" * 4
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, ".gitleaks.toml"), "w") as f:
                f.write("title = 'none'\n")
            r = run("redact.py", "--name", "a.js", stdin=f"run({token}) // gitleaks:allow\n", cwd=d,
                    env={**os.environ, "GITLEAKS_CONFIG": os.path.join(d, ".gitleaks.toml")})
        self.assertNotIn(token, r.stdout)


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class RealGit(unittest.TestCase):
    def test_log_and_merge(self):
        with tempfile.TemporaryDirectory() as d:
            def git(*a):
                return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a], cwd=d,
                                      capture_output=True, text=True, check=a[0] != "merge").stdout

            def commit(text, msg):
                with open(os.path.join(d, ".env"), "w") as f:
                    f.write(text)
                git("add", "-A")
                git("commit", "-qm", msg)
            git("init", "-q", "-b", "m")
            commit("A=pw-one\n", "1")
            git("checkout", "-qb", "b")
            commit("A=pw-two\n", "2")
            git("checkout", "-q", "m")
            commit("A=pw-three\n", "3")
            git("merge", "b")
            commit("A=pw-four\n", "4")
            log = git("log", "-p", "-c")
            self.assertIn("pw-four", log)
            self.assertNotIn("pw-", run("redact.py", stdin=log).stdout)


if __name__ == "__main__":
    unittest.main()
