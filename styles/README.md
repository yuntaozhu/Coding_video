# Style playbooks

OpenMontage-adapted visual contracts. Prefer the `.json` files at runtime
(`lib/production/playbook.py`). Keep `.yaml` as human-editable mirrors.

| Playbook | Use |
|----------|-----|
| `teacher-explainer` | Clay desk / education story films |
| `clean-professional` | Sprint review / SaaS / toolkit default |
| `documentary-stills` | Faceless history / essay documentary |
| `whiteboard-explainer` | Kinetic whiteboard / diagram explainers |

Reference from `artifacts/scene_plan.json`:

```json
"style_playbook": "teacher-explainer"
```

Optional `brand_bridge` in the playbook pulls palette overrides from
`brands/<name>/brand.json`.
