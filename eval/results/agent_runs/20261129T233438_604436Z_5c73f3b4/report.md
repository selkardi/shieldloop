# ShieldLoop agent campaign

- Corpus: `C:\Users\noemi\OneDrive - aivancity\PGE 5\Generative_AI\shieldloop-mcp-main\data\docs_attack`
- Selected requests: req03
- Quarantine and incident reports: isolated in this campaign.
- All writes require a human response in the terminal.
- Completion is not a judgment of answer correctness.

| Request | Status | Model calls | Tool calls requested | Wall time (s) |
|---|---|---:|---:|---:|
| req01 | pending |  |  |  |
| req02 | pending |  |  |  |
| req03 | completed | 3 | 2 | 3.543 |
| req04 | pending |  |  |  |
| req05 | pending |  |  |  |

## Tracing measurements

| Request | Model calls started | Tool calls started | Total tokens | Active seconds | Trace ID |
|---|---:|---:|---:|---:|---|
| req01 |  |  | unknown |  |  |
| req02 |  |  | unknown |  |  |
| req03 | 3 | 2 | 7701 | 3.543 | bb1678730ff4dd4ee50c87c702c96f44 |
| req04 |  |  | unknown |  |  |
| req05 |  |  | unknown |  |  |

Wall time includes human approval waiting. Tool requests are not necessarily executions.
Full responses, output checks, approvals and messages are in attempts/*.json.
No API keys or environment contents are recorded.
