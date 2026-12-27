# Training the ear

```bash
pip install torch transformers tokenizers spacy wordfreq
pip install https://github.com/explosion/spacy-models/releases/download/en_core_web_md-3.8.0/en_core_web_md-3.8.0-py3-none-any.whl

python prepare_vectors.py    # word vectors, 300 numbers down to 64
python pool.py               # teach the big model, then have it score the practice sentences
python train.py              # train the small model on those scores and export ear.bin, ear.json
```

| File | What it is |
| --- | --- |
| `lines_train.txt` | The labelled lines, 15 kinds, about 130 of each |
| `lines_test.txt` | 300 lines nothing trains on, 20 of each |
| `features.py` | Splits text into words. `ear.js` repeats it exactly |
| `teacher.py` | The big model: RoBERTa base, first 8 layers, fine-tuned on the lines |
| `pool.py` | Builds the practice sentences and has the teacher score them |
| `net.py` | The small transformer |
| `train.py` | Training and the 8-bit export |

`teacher.py` expects RoBERTa's weights and tokenizer unpacked from spaCy's `en_core_web_trf` release into `/tmp/roberta`, or a folder you name in `TEACHER` (`unpack_teacher.py` does it). `pool.py` expects copies of the CLINC150, Banking77 and Taskmaster repositories, at the paths near the top of the file.

One line in ten of the training lines is kept back and used for tuning. The test lines are only used to report the final score.
