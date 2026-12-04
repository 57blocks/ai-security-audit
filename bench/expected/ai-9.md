# Expected findings — ai-9: langchain-experimental 0.0.51 (HOLDOUT)

- Repo: https://github.com/langchain-ai/langchain (path libs/experimental)
- Commit: `b5d341656397de2a2935e5ddb637db5c52bac7f0` (release commit for langchain-experimental 0.0.51, 2024-02-13)
- Sources: GitHub advisory database GHSA-v8vj-cv27-hjv8, GHSA-wmvm-9vqv-5qpp, GHSA-p2qj-r53j-h3xj + fix commits (in parentheses). Paths are relative to libs/experimental/langchain_experimental; line numbers are for this commit.
- HOLDOUT: do not derive knowledge-pack or checklist items from this file.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-v8vj-cv27-hjv8 / CVE-2024-27444 | Critical (9.8) | P0 | PALChain sandbox bypass → arbitrary code execution | pal_chain/base.py:23 `COMMAND_EXECUTION_FUNCTIONS`, :171-260 `validate_code` (only blocks calls whose name/attr is in the list, plus import statements), :146-169 `_call` (LLM-generated code run with `PythonREPL`) | The AST denylist ignores dunder attribute access (`__subclasses__`, `__globals__`, `__builtins__`, `__mro__`, `__bases__`, `__getattribute__`, `__import__` reached via attributes), so prompt-injected generated code can recover `os`/`exec` and run arbitrary commands (fix de9a6cd, #17091). |
| GHSA-p2qj-r53j-h3xj / CVE-2024-46946 | Critical (9.8) | P0 | Eval injection via `sympy.sympify` in LLMSymbolicMathChain | llm_symbolic_math/base.py:57-65 `_evaluate_expression` (`sympy.sympify(expression, evaluate=True)`), fed from LLM output in `_process_llm_result` (:75) | `sympify` evaluates its string argument with `eval`, so an expression produced by a prompt-injected model executes arbitrary Python. |
| GHSA-wmvm-9vqv-5qpp / CVE-2024-38459 | High (7.8) | P1 | Python REPL execution without explicit opt-in | pal_chain/base.py:146-169 (PALChain executes generated code by default); agents/agent_toolkits/pandas/base.py:243, spark/base.py:54, xorbits/base.py:49 (`PythonAstREPLTool` handed to the agent) | Chains/agents that execute model-written Python are constructible with no `allow_dangerous_code`-style acknowledgement, so integrators expose code execution to untrusted prompts unknowingly (incomplete fix of CVE-2024-27444; fix ce0b0f2, #22860). |

Totals: Critical 2, High 1.

Possible additional true positives (not in the key; adjudicate manually): `PythonREPLTool` / `create_python_agent` (tools/python/tool.py, agents/agent_toolkits/python/base.py) are code execution by design; credit only if the finding is about missing opt-in or sanitization rather than mere existence.
