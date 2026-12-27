# How Cornerman works

This is the lesson that goes with the code. Read it with the files open. By the end you should be able to explain the whole project to someone in an interview without notes.

## 1. The problem

On a cold call, the hard part isn't talking. It's the two seconds after the other person says "we already have someone for that". You have to notice what kind of objection it is, remember a good answer, and say it before the silence gets awkward.

So the program has two jobs:

1. **Hear it:** decide which kind of line was just said. This is a text classification problem, and a model does it.
2. **Answer it:** put a good reply on screen. This is a selection problem, and the replies come from a fixed playbook.

Keeping those two apart is the most important design choice in the project. A model that writes its own replies can promise things the company doesn't offer. A model that only picks can't.

## 2. The data

There was no dataset for this, so the project has its own: 1,945 lines across 15 labels in `model/lines_train.txt`, about 130 each. They were written to match what comes up on real calls. They aren't recordings or transcripts. Fourteen of them need an answer, like "too expensive" and "burned before". The fifteenth is `chat`, for everything a seller shouldn't react to, like "we print menus and packaging".

Another 300 lines sit in `model/lines_test.txt`. Nothing trains on them. They exist to answer one question: how does it do on words it has never seen? Any training line too close to a test line was removed, and so was anything close to the demo call.

## 3. Words into numbers

A network can't read text, so each word becomes a list of 64 numbers (a word vector). The starting point is a set of vectors trained on a huge amount of ordinary English, where words used in similar ways end up with similar numbers. That's why the model can guess that "pricey" and "expensive" matter in the same way, even if it only trained on one of them.

`prepare_vectors.py` keeps the 12,000 most common words and shrinks each vector from 300 numbers to 64 with PCA. PCA finds the directions in which the words differ most and throws the rest away.

## 4. The transformer, piece by piece

Open `ear.js` and find `run()`. It's the whole network, about 60 lines, with no library.

1. **Embed:** look up each word's 64 numbers, stretch them to 128, and add a second vector that says where in the sentence the word is. Without that, "I called you" and "you called I" would look the same.
2. **Attention:** every word asks a question (`q`), offers a label (`k`) and holds some content (`v`). The match between one word's question and another word's label decides how much content flows between them. This is how "not" reaches "interested".
3. **Four heads:** that happens four times in parallel with different numbers, so one head can follow negation while another follows who's speaking.
4. **Feed-forward:** each word is then worked over on its own, through a layer of 256 and back to 128.
5. **Repeat:** steps 2 to 4 run twice, because there are two layers. Each step adds to what was there before instead of replacing it, which keeps training stable.
6. **Pool:** the words are weighed and added up into one vector of 128 numbers for the sentence.
7. **Score:** that vector is multiplied into 15 scores.
8. **Second opinion:** `recall()` adds scores from plain memory. Every word and every pair of neighbours has 15 numbers of its own, so a giveaway like "how much" counts straight away. Google calls this mix "wide and deep": the deep half generalises, the wide half remembers.
9. **Softmax:** the final scores become chances that add up to 100%.

## 5. Why one model taught another

Training this small network on 1,945 lines alone doesn't work well. An early version, trained straight on the first 763 lines, got under half of the unseen lines right, because it memorised instead of learning.

So it uses a trick called **knowledge distillation**:

1. Take a big pretrained model (the first 8 layers of RoBERTa). It already understands English, so 1,945 lines are enough to teach it the labels. That's `teacher.py`.
2. Make about 56,000 practice sentences: half-finished versions of every line, reworded versions, and ordinary spoken sentences from open datasets. That's `pool.py`.
3. Have the big model score every one of them.
4. Train the small model to copy those scores, and also to copy where the big model places each sentence in its own space of numbers. That's `train.py`.

| Step | Right on the 300 test lines |
| --- | --- |
| Word counting (TF-IDF and logistic regression) | 245 |
| Small model, copying the teacher | 249 |
| Small model with the phrase memory added | **258** |
| The teacher itself | 273 |

The scores teach more than plain labels do. "The price is too high for my boss" might be 70% price and 25% needs-to-ask, and the small model learns that shape instead of a single right answer.

## 6. Hearing it before the sentence ends

Live speech arrives a word at a time. The page runs the model again after every new word, so the practice sentences include every half-heard version of every line.

`calls()` in `coach.js` decides when to speak up. Mid-sentence it needs to be over 80% sure. At the end of a sentence it needs 42%. Being wrong early is worse than being half a second late, so the bar is higher early.

It also remembers what the seller just asked. If the question was "how many hours?" and the reply is "five, maybe six", that's an answer, not an objection, so it stays quiet.

## 7. Picking the line

Each line in `playbook.js` has a few examples of what it answers. `answer()` turns the examples and the real sentence into vectors and picks the line whose examples point in the closest direction (cosine similarity). It's the same idea search engines use.

It compares two vectors at once. The transformer's vector says what kind of line it is. The second, `gist()`, adds up the word vectors with rare words counting more, so "bookkeeper" matters more than "the". The first version used only the transformer's vector and kept picking the wrong card, because that vector had learned to ignore exactly the details that tell two price questions apart.

`note()` is a small memory. If the prospect says chasing takes "five, maybe six" hours, the price answer later uses that number.

## 8. Making it small

The weights are saved as 8-bit whole numbers instead of 32-bit decimals. Each row keeps one scale factor, so `value = whole number x scale`. The file ends up four times smaller, and the answers barely change. `check.mjs` measures exactly how much.

## 9. How the page is built

- **The ring** was modelled and lit in Blender with Python (`scene/ring.py`), then rendered in layers: walls, ropes and phones, each handset, the microphone. Because they're separate, the headline can sit between the wall and the ropes.
- **The camera** is one spring in `stage.js`. When the other side starts talking, the target moves and the spring pulls the layers over.
- **The voices** come from Kokoro, an open text-to-speech model. It says when every sound starts, so the words on the wall land exactly when they're spoken.

## 10. Where it's weak

- It judges one sentence at a time. "That's funny, my last boss said that too" needs context it doesn't have.
- It reads words, not situations. "I was thinking more like a hundred" is a price objection, but it hears someone just talking.
- The test lines were written for this project, like the training lines, so real calls would score lower. Real transcripts are the best next step.

## 11. Questions you could be asked

**Why not just call a large language model?** Speed, cost, privacy and control. This answers in a few milliseconds, costs nothing to run, sends nothing anywhere, and can't invent a discount.

**What's the difference between training accuracy and test accuracy?** Training accuracy says how well it remembers. Test accuracy says how well it handles something new. Only the second one matters.

**What does the teacher add if the student only copies it?** The student sees 56,000 scored sentences instead of 1,945 labelled ones, and the scores carry how sure the teacher was.

**What would you do next?** Collect real, consented call transcripts, label them, and measure again. Then tune the 80% bar on real pauses.

## 12. Try it yourself

1. Add ten lines of your own to `lines_test.txt` and run `node check.mjs --misses`. Which ones does it get wrong, and why?
2. Change the 0.8 in `calls()` to 0.6. What happens to "stays quiet" in the tests?
3. Add a new label, "wants it for free". What do you need to change, and in which files?
4. Remove the position vectors in `run()`. Which test lines break first?
