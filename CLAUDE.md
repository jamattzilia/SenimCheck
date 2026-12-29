# SenimCheck: context for Claude Code

This file carries over the context of a Claude chat. Talk to the user in Russian. The project, slides, report and defence are in English.

## Task

- Group final project (5 students), course AI in Cybersecurity, Network Security programme, 2nd year. Defence: 29 December 2026.
- Deliverables: source code, working prototype, report (5-10 pages), presentation (8-12 slides), team contribution report. Talk 10-15 minutes, questions 5 minutes.
- Slide order: title and team, problem, relevance, existing solutions, our solution, data, model and architecture, results, demo, conclusion.
- Points: problem 10, research 10, data 10, model 15, evaluation 10, working system 20, originality 5, documentation 5, presentation 5, individual defence 10.
- AI tools are allowed, but students must show their own contribution and explain the code. Do not invent contributions in the contribution report.

## State

- Done: data, training, evaluation, Streamlit interface, tests, README.
- Version 3 ignores numeric dates and times (`DATE_RE` in `src/textnorm.py`), because only safe templates had dates. Details in README.md, Error analysis.
- Version 4 adds 56 templates, a Latin copy and copies with an extra number for each template message (`with_augmentation` in `src/train.py`), and judges link-only messages by link rules alone (`src/predict.py`).
- The Telegram test now excludes 118 messages that matched training messages.
- The trained model is not in Git, because it was partly trained on sets without a licence. It is only in the ZIP archive.
- Waiting for the team: about 60 real messages (12 each), names and roles, a native-speaker check of the Kazakh templates, a check of the domains in `src/links.py`.
- To do: real messages from the team, team names and contributions. Slides and report are kept outside this repository.

The team sends messages as `мошенник | kk | текст` or `обычное | ru | текст` (`безопасно` also means safe). Convert them to `data/real_messages.tsv` (tab-separated: text, label 1 or 0, scheme empty, lang). Check that personal data is removed.

## Rules for this project

- Settings were chosen on cross-validation and `data/dev_set.tsv`. Never tune on the independent test, the Telegram test or `real_messages.tsv`.
- Never put `data/external/`, `data/dataset.csv` or `reports/test_errors.csv` in a public repository: they contain messages from sets without a licence.
- Say openly that the templates and the development set are AI-written.
- Current numbers are in `reports/metrics.json`, their limits in README.md.

## Commands

```bash
python -m src.external     # download public data
python -m src.train        # train, evaluate, write reports/ and models/
python -m pytest
streamlit run app.py --server.address localhost
```

## Tried and rejected

- KazNERD news as safe Kazakh text: the model missed more Kazakh scams.
- Telegram data at full weight: fewer family and bank scams were found.
- Averaging two models: no clear gain, harder to explain.
- XLM-RoBERTa: not tried, too risky the day before the defence.
