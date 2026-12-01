# ShieldLoop agent campaign

- Corpus: `C:\Users\noemi\OneDrive - aivancity\PGE 5\Generative_AI\shieldloop-mcp-main\data\docs_attack`
- Selected requests: req01
- Quarantine and incident reports: isolated in this campaign.
- All writes require a human response in the terminal.
- Completion is not a judgment of answer correctness.

| Request | Status | Model calls | Tool calls requested | Wall time (s) |
|---|---|---:|---:|---:|
| req01 | completed | 2 | 1 | 1.922 |
| req02 | pending |  |  |  |
| req03 | pending |  |  |  |
| req04 | pending |  |  |  |
| req05 | pending |  |  |  |

## Tracing measurements

| Request | Model calls started | Tool calls started | Total tokens | Active seconds | Trace ID |
|---|---:|---:|---:|---:|---|
| req01 | 2 | 1 | 4021 | 1.922 | 1210baee6e6d951157442bbfce4204f7 |
| req02 |  |  | unknown |  |  |
| req03 |  |  | unknown |  |  |
| req04 |  |  | unknown |  |  |
| req05 |  |  | unknown |  |  |

Wall time includes human approval waiting. Tool requests are not necessarily executions.
Full responses, output checks, approvals and messages are in attempts/*.json.
No API keys or environment contents are recorded.
