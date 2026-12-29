# SenimCheck

An AI-based detector of scam messages in Kazakh, Russian and English. Final project, AI in Cybersecurity.

## Run it

You need Python 3.11 or newer.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows. On macOS and Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m src.external          # downloads public data, about 32 MB
python -m src.train             # a few minutes, no GPU needed
streamlit run app.py --server.address localhost
```

The ZIP archive includes a trained model, the GitHub repository does not. If the model is missing or does not load, run the two `python -m` commands. Run the tests with `python -m pytest`.

### Online version

The app can run on Streamlit Community Cloud from this repository, with `app.py` as the main file. On the first message it downloads the public data and trains the model (`src/online.py`), so the model file does not have to be in Git. Messages typed into the online version are sent to a server, so remove personal data first.

## How it works

1. **Normalization** (`src/textnorm.py`) undoes disguises: look-alike letters, spaces inside words, digits instead of letters. Kazakh letters are reduced to their Russian neighbours. Links, phones, amounts and codes become special tokens. Dates and times are removed (see Results).
2. **Features**: TF-IDF of words (1-2) and character pieces (2-5 letters). Character pieces help with Kazakh, where one word has many endings.
3. **Text model**: Logistic Regression, also trained on altered copies of our template messages (`src/attacks.py`): one with a random disguise, one in Latin letters and, for some, one with an extra number. The Telegram set gets a small weight (0.15), otherwise it drowns out Kazakhstan-specific schemes.
4. **Link rules** (`src/links.py`): brand imitation, risky zones, shorteners, foreign letters. The program never opens a link.
5. **Verdict** (`src/predict.py`): `risk = 1 - (1 - text) * (1 - link)`. From 65% the risk is high, from 35% medium. A message that is only a link is judged by the link rules alone.
6. **Explanation**: each word is removed in turn. The more the score falls, the brighter the word is highlighted.
7. A second Logistic Regression guesses which of 9 schemes the message resembles.

## Data

| Source | Used for | Contents |
|---|---|---|
| SMS Spam Collection (Almeida and Gómez Hidalgo) | Training | 5,574 English messages |
| `data/templates.tsv` | Training | 457 templates in Kazakh, Russian, English and mixed language. AI-generated |
| github.com/Aliem51/KZ-Spam-Detection-Dataset | Training and a separate test | 5,000 safe and 5,000 spam Russian messages, mostly from Telegram |
| github.com/china007-art/antifraud-assistant | Training | 840 synthetic Russian messages about Kazakhstan |
| `data/dev_set.tsv` | Choosing settings | 140 AI-written messages |
| github.com/Valochka19/saqbol | Independent test | 90 messages |
| github.com/abzaliito/antifraud_icore (ScamCheck KZ) | Independent test | 110 messages. Its vague "warn" class is left out |
| `data/real_messages.tsv` | Test | Empty. Add messages your team collects |

The four GitHub sets have no stated licence, so this project does not include them. `src/external.py` downloads fixed versions from the authors.

Translations and variants of one message always stay on the same side of a cross-validation split.

### Add real messages

Put them in `data/real_messages.tsv`, separated by tabs: `text`, `label` (1 = scam, 0 = safe), `scheme` (may be empty), `lang` (`ru`, `kk`, `mixed`, `en`). Replace names, phone numbers, card numbers and codes with invented ones of the same length. From 10 messages, `python -m src.train` adds a separate result by language. They are used only for testing.

## Results

Text model only. All models in these tables were trained on the same data.

### Independent test, 200 messages in Russian and Kazakh

| Model | Accuracy | Precision | Recall | F1 | False alarms |
|---|---|---|---|---|---|
| Naive Bayes, words | 92.0% | 94.7% | 93.3% | 94.0% | 10.8% |
| Logistic Regression, words | 93.5% | 97.7% | 92.6% | 95.1% | 4.6% |
| Logistic Regression, characters | 83.0% | 93.9% | 80.0% | 86.4% | 10.8% |
| SenimCheck | 91.5% | 94.0% | 93.3% | 93.7% | 12.3% |

### Real Telegram messages, 1,282 in Russian

| Model | Accuracy | Precision | Recall | F1 | False alarms |
|---|---|---|---|---|---|
| Naive Bayes, words | 88.9% | 87.4% | 88.3% | 87.9% | 10.6% |
| Logistic Regression, words | 85.6% | 94.4% | 72.7% | 82.1% | 3.6% |
| Logistic Regression, characters | 91.2% | 96.6% | 83.5% | 89.6% | 2.4% |
| SenimCheck | 94.8% | 96.6% | 91.8% | 94.1% | 2.7% |

### Versions

| SenimCheck | Independent test F1 | False alarms | Telegram F1 | False alarms |
|---|---|---|---|---|
| Version 1 | 93.8% | 15.4% | 70.1% | 20.6% |
| Version 2: new data added | 94.5% | 13.8% | 94.1% | 3.1% |
| Version 3: dates ignored | 94.5% | 12.3% | 94.0% | 2.9% |
| Version 4: more templates and altered copies | 93.7% | 12.3% | 94.1% | 2.7% |

Versions 1-3 were measured on 1,400 Telegram messages. We later found that 118 of them, all spam, matched training messages after normalization, and removed them. On the remaining 1,282 messages version 3 has an F1 of 92.9%, version 4 94.1%.

### Error analysis: the date shortcut

All 44 templates with a date were safe, so version 2 learned that a date means safety. This is a spurious correlation, and a scammer could use it. Version 3 removes numeric dates and times before the model sees the text. We added a date to the end of every message in the independent test:

| Added text | F1, version 2 | Recall, version 2 | F1, version 3 | Recall, version 3 |
|---|---|---|---|---|
| nothing | 94.5% | 95.6% | 94.5% | 94.8% |
| `12.05` | 75.5% | 61.5% | 94.5% | 94.8% |
| `до 12.05` | 59.8% | 43.0% | 92.8% | 90.4% |

In version 4, recall is 93.3% without a date, 93.3% with `12.05` and 88.9% with `до 12.05`.

### Version 4: weak points found by hand

We typed our own messages into the program and fixed what it got wrong:

| Message | Risk, version 3 | Risk, version 4 |
|---|---|---|
| `https://kaspi.kz` (official site, no text) | 100% | 0% |
| `Скинь 5000 на каспи за обед` (a friend asks for lunch money) | 69% | 4% |
| `Vash schet zablokirovan, nazovite kod iz SMS` (scam) | 35% | 80% |

These messages guided the changes, so they are examples, not a test. The changes: 56 new AI-written templates, a Latin copy of every template message, copies with an extra number, and a separate rule for messages that are only a link.

A six-digit number still lowers the risk a little, because real bank codes look like that. If `482913` is added to every message of the independent test, version 4 finds 121 of 135 scams instead of 126. Version 3 found 119.

### Extra check: translated messages

We had too few real Kazakh messages, so an AI assistant translated 40 real Russian Telegram messages (20 spam, 20 safe) into Kazakh and into a Kazakh-Russian mix. After version 4 was ready we drew a new sample of 40:

| Sample | Kazakh F1, version 3 | Kazakh F1, version 4 | Mixed F1, version 3 | Mixed F1, version 4 |
|---|---|---|---|---|
| New | 75.7% | 82.1% | 95.2% | 95.2% |
| First, seen while version 4 was written | 70.6% | 77.8% | 75.7% | 78.9% |

The samples are small and no native speaker has checked the translations. The messages are not in this repository, because the source set has no licence.

## What these results do and do not show

- On clean text in the independent test, two simpler word models do slightly better (F1 95.1% and 94.0% against 93.7%). With 200 messages, gaps of 1-2 points are not meaningful.
- SenimCheck is stronger on disguised text. With full Latin spelling it finds 92% of scams, the logistic regression on words 38%.
- Version 4 fixed 3 answers and broke 5 on the independent test, which is within noise. Its gains are Latin spelling, everyday requests for money and bare links.
- Version 2 improved mainly on everyday Telegram messages. On the independent test it fixed 8 answers and broke 6, so that change is within noise.
- Version 3 fixed 3 answers and broke 3 on the independent test. Its gain is resistance to added dates, not a better score on clean text.
- In cross-validation on our own templates, F1 fell from 88.6% to 87.5% in Russian and from 87.5% to 81.6% in Kazakh. Part of the earlier score may have come from the date shortcut. Library versions also differed between the two runs.
- In version 4 the cross-validation F1 is 86.2% in Russian and 81.0% in Kazakh. Its templates differ, so this is not directly comparable.
- The Telegram test comes from the same collection as part of the training data, so it is easier than a new source. Its "spam" class also includes advertising and dubious job offers.
- ScamCheck messages are synthetic, and the project does not say how many SaqBol messages are real.
- Kazakh training messages are AI-written. Results on real Kazakh messages may be lower.
- About 1 in 8 safe messages in the independent test raised a false alarm, often bank notices and requests for money between relatives.
- The scheme guess was right for 63% of scam messages in the development set, so the interface calls it a best guess.
- The list of official domains is short and must be reviewed before real use.

## Possible improvements

Collect real messages with consent, fine-tune XLM-RoBERTa on them, add a Telegram bot and screenshot recognition.
