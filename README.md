# Cornerman

A live sales call copilot. It listens to a call, hears the objection, and puts the next line in front of the seller before the silence gets awkward.

The AI is a small transformer that runs in the visitor's browser. No server, no API key, nothing sent anywhere.

**[Step into the ring](https://kaelvyx.github.io/cornerman/)**

![Two giant telephones, one blue and one red, face each other in a boxing ring](img/share.jpg)

## Try it

- **Play the call:** a 75-second sales call plays out loud. The words land on the wall as they're spoken, the model scores them one by one, and a card with the next line drops the moment it's sure
- **Your turn:** type or say anything a prospect would say, and see what it hears and what it would answer
- **Tale of the tape:** the small model against the big one that taught it, measured on the same 300 lines, with its real mistakes listed

I sell over the phone, and the hard part is never the script. It's the two seconds after "we already have someone for that". This is the tool I'd want in those two seconds.

## Results

Every score is on the same 300 test lines, which no model trained on.

| Model | Size | Right |
| --- | --- | --- |
| Word counting (TF-IDF and logistic regression) | | 245 of 300 (81.7%) |
| **Cornerman's ear, in the browser** | **1.3 MB** | **258 of 300 (86.0%)** |
| The teacher (RoBERTa base, first 8 layers) | 383 MB | 273 of 300 (91.0%) |

There are 15 labels, so guessing would get about 7%.

## How it works

| Part | File | What it does |
| --- | --- | --- |
| The ear | `ear.js` | A 2-layer transformer with a phrase memory, in plain JavaScript with no libraries. Reads the words so far and scores 15 kinds of line |
| The coach | `coach.js` | Decides when it's sure enough to speak, picks the closest line, and remembers facts like hours and days |
| The playbook | `playbook.js` | Every line it can say. Fixed text, so it can't invent an offer |
| The stage | `stage.js`, `style.css` | The camera, the words on the wall, the cards and the call |
| Training | `model/` | The data, the teacher, the distillation and the export |
| The set | `scene/ring.py` | Models and renders the ring in Blender |
| The voices | `voice/make_voices.py` | Speaks the call with an open voice model and times every word |

A small model can't learn this well from 1,945 examples. So a much larger pretrained model learned the labels first, then scored about 56,000 practice sentences, many of them cut off halfway. The small model learned from those scores. That's called knowledge distillation, and it's explained step by step in the lesson: [HOW_IT_WORKS.md](HOW_IT_WORKS.md).

## Tests

```bash
node check.mjs            # add --misses to see every line it gets wrong
```

It checks that the JavaScript model gives the same answers as the Python one, scores the test lines, plays the whole call to make sure every objection is caught, and confirms it never pitches to someone who says to stop calling.

## Run it yourself

```bash
python -m http.server 8000    # then open http://localhost:8000
```

There's no build step. To train it again, see `model/README.md`.

## What it isn't

- The call on the page is a script read by computer voices. The model does spot every objection in it by itself, and none of the call's lines are in its training data
- The training and test lines were written for this project. They aren't recordings of real calls, so real calls would score lower
- It doesn't join real phone calls. That would need a phone provider, live transcription and everyone's consent to be recorded

## Credits

Voices by [Kokoro](https://github.com/hexgrad/kokoro) (Apache 2.0). Word vectors and teacher weights from [spaCy](https://github.com/explosion/spacy-models) (MIT). Practice sentences from [CLINC150](https://github.com/clinc/oos-eval), [Banking77](https://github.com/PolyAI-LDN/task-specific-datasets) and [Taskmaster](https://github.com/google-research-datasets/Taskmaster). Type is [Sofia Sans](https://github.com/lettersoup/Sofia-Sans) (OFL).

## License

MIT
