# Truth Reckoning: Planning

Planning documents for **Truth Reckoning**, a Django news application in
which independent journalists write articles, editors review and approve
them, and readers follow the publications and journalists they trust.

## Documents

| File | Contents |
|---|---|
| [requirements.md](requirements.md) | Roles, user stories, functional and non-functional requirements, scope, assumptions, and how each task step is covered |
| [data_model.md](data_model.md) | The tables, their links and delete rules, and how they are normalised to third normal form |
| [ui_layout.md](ui_layout.md) | Visual style, navigation by role, every page and its URL, wireframes, user journeys |
| [access_control_and_security.md](access_control_and_security.md) | Roles, groups and permissions, the three layers of checks, website and API access matrices, data security |
| [api_design.md](api_design.md) | The REST API's endpoints, token authentication, serializers, the approval signal design, and the API test plan |
| [failure_handling.md](failure_handling.md) | Defensive coding: what happens when things go wrong, and how the system recovers |

## Diagrams

| Diagram | Shows |
|---|---|
| [Data model](diagrams/data_model.pdf) | Every table, its columns, and how the tables link |
| [Approval sequence](diagrams/approval_sequence.pdf) | An editor approving an article: the signal, the subscriber emails and the POST to `/api/approved/` |
| [Site map](diagrams/site_map.pdf) | Every page and how they link, color-coded by role |
| [Wireframes](wireframes/) | Layout sketches of six key pages |
