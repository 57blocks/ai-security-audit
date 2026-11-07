# Variant analysis and chain synthesis

Used by sec-audit Step 4, after a P0/P1 is confirmed or likely (variants) and after all findings have a level (chains).

## Variant analysis
A confirmed bug is evidence that the same mistake was made elsewhere. For every P0/P1 at `confirmed` or `likely`, search the whole scope at three levels:

| Level | What to search | Example |
|---|---|---|
| Lexical | The same API, helper, flag or string | another `filter(**request.GET)`, another `verify=False`, another `@csrf_exempt` |
| Structural | The same shape in sibling code | every other action of the same ViewSet, every handler that calls the same loader without the owner check, every importer that skips the serializer |
| Logical | Another way to break the same invariant | the same "tenant must match" rule broken through search, export, the WebSocket channel or the background job |

For each hit:
- Same root cause and the same code change fixes it → add its location to the original finding.
- Needs a different fix or a different exploit path → a new candidate. It goes through Step 4 like any other and, if it holds, becomes its own finding with `variantOf` set to the original ID.
- Checked and safe → one line in the appendix ("Variant search"), with the line that protects it.

Write the searches you ran (patterns and scope) in the appendix, so a reviewer can repeat them. When the git history is available, also search for an earlier fix of the same class that was applied to only some locations.

## Chain synthesis
Findings are rated independently, but an attacker combines them. After every finding has a level:
1. List the P2 and P3 findings, the dismissed entries kept as "real weakness, not exploitable alone", and every finding of any level whose impact needs another finding first.
2. For each pair or triple that shares an entry point, a principal, a credential, a piece of data or a state, ask whether one supplies what another needs: an identifier leak plus an IDOR that needs the identifier; a self-XSS plus a login CSRF; an open redirect plus an OAuth flow; a cache that ignores a header plus a header that changes the response; a low-privilege write plus a privileged reader that renders it.
3. Trace each possible chain from the attacker's first action to the impact, counting the victim actions it needs. A chain nobody traced end to end cannot be reported.
4. A chain that holds becomes its own finding with `chain` listing the member IDs, `category` set to the item of the final impact, and a level set by the combined impact and the hardest step. Members keep their own levels.
5. Write the pairs you considered and why each did or did not chain in the appendix ("Chain synthesis").
