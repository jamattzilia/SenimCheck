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
streamlit run app.py
```

A trained model is included. If it does not load, your library versions differ: run the two `python -m` commands. Run the tests with `python -m pytest`.

## How it works

1. **Normalization** (`src/textnorm.py`) undoes disguises: look-alike letters, spaces inside words, digits instead of letters. Kazakh letters are reduced to their Russian neighbours. Links, phones, amounts and codes become special tokens.
2. **Features**: TF-IDF of words (1-2) and character pieces (2-5 letters). Character pieces help with Kazakh, where one word has many endings.
3. **Text model**: Logistic Regression, also trained on disguised copies (`src/attacks.py`). The Telegram set gets a small weight (0.15), otherwise it drowns out Kazakhstan-specific schemes.
4. **Link rules** (`src/links.py`): brand imitation, risky zones, shorteners, foreign letters. The program never opens a link.
5. **Verdict** (`src/predict.py`): `risk = 1 - (1 - text) * (1 - link)`. From 65% the risk is high, from 35% medium.
6. **Explanation**: each word is removed in turn. The more the score falls, the brighter the word is highlighted.
7. A second Logistic Regression guesses which of 9 schemes the message resembles.

## Data

| Source | Used for | Contents |
|---|---|---|
| SMS Spam Collection (Almeida and Gómez Hidalgo) | Training | 5,574 English messages |
| `data/templates.tsv` | Training | 401 templates in Kazakh, Russian, English and mixed language. AI-generated |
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
| Naive Bayes, words | 90.0% | 92.6% | 92.6% | 92.6% | 15.4% |
| Logistic Regression, words | 93.5% | 96.9% | 93.3% | 95.1% | 6.2% |
| Logistic Regression, characters | 90.5% | 96.0% | 89.6% | 92.7% | 7.7% |
| SenimCheck | 92.5% | 93.5% | 95.6% | 94.5% | 13.8% |

### Real Telegram messages, 1400 in Russian

| Model | Accuracy | Precision | Recall | F1 | False alarms |
|---|---|---|---|---|---|
| Naive Bayes, words | 89.6% | 89.7% | 89.4% | 89.6% | 10.3% |
| Logistic Regression, words | 84.9% | 96.2% | 72.6% | 82.7% | 2.9% |
| Logistic Regression, characters | 91.4% | 96.6% | 85.7% | 90.8% | 3.0% |
| SenimCheck | 94.2% | 96.7% | 91.6% | 94.1% | 3.1% |

### Before and after adding the new data

| SenimCheck | Independent test F1 | False alarms | Telegram F1 | False alarms |
|---|---|---|---|---|
| Version 1 | 93.8% | 15.4% | 70.1% | 20.6% |
| Version 2 | 94.5% | 13.8% | 94.1% | 3.1% |

## What these results do and do not show

- On clean text in the independent test, the simpler word model does slightly better. With 200 messages, a gap of 1-2 points is not meaningful.
- SenimCheck is stronger on disguised text. With full Latin spelling it finds 87% of scams, the word model 44%.
- Version 2 improved mainly on everyday Telegram messages. On the independent test it fixed 8 answers and broke 6, so that change is within noise.
- The Telegram test comes from the same collection as part of the training data, so it is easier than a new source. Its "spam" class also includes advertising and dubious job offers.
- ScamCheck messages are synthetic, and the project does not say how many SaqBol messages are real.
- Kazakh training messages are AI-written. Results on real Kazakh messages may be lower.
- About 1 in 7 safe messages in the independent test raised a false alarm, often bank notices and requests for money between relatives.
- The scheme guess was right for 61% of scam messages in the development set, so the interface calls it a best guess.
- The list of official domains is short and must be reviewed before real use.

## Possible improvements

Collect real messages with consent, fine-tune XLM-RoBERTa on them, add a Telegram bot and screenshot recognition.
