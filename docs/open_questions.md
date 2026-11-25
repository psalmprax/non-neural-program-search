# Open questions

What has not been tested, in rough order of how much it could change the picture.

## 1. Scale beyond languages designed for this project

Every result is on two small languages written for the project, with programs of at most seven
steps. Proposed next step: rebuild the head-to-head comparison on the DeepCoder language, the
standard benchmark language for this kind of search, with longer programs.

## 2. Can the 24 operations grow into hundreds?

Analysis only; nothing below the "evidence" column has been measured beyond what it states.

| Where the operations sit | At 24 | At hundreds | Evidence so far |
|---|---|---|---|
| As perception (feature transforms) | 523 to 1,435 candidate wires | Grows in proportion: about 4,200 to 11,800 candidates at 200 operations. Selection still keeps 120 to 160. | Tested in development at 421 operations (8,860 candidates). Accuracy was unchanged (95.3% against 95.0%), and selection took about two and a half minutes instead of 20 seconds. |
| As actions (the output layer) | 1,000 candidates cover every 1- and 2-step program (600 of them). | 1,000 candidates cannot cover the 2-step programs (200 x 200 = 40,000). Everything depends on the guide ranking the right move near the top. | Not tested. One discouraging hint: adding 24 mined sequences as extra actions, with no learned guide, cut blind search from 527 to 414 solved of 1,000 in study 2. |
| The tree ensemble | One set of trees per operation | Training and each decision cost about 8 times more at 200, and each operation gets about an eighth of the examples. | Not tested. |

Perception scales; the risk is action. A neural net has a real advantage there: its output layer
shares what it learns across similar operations, and separate trees per operation do not.

The design expected to work is families with arguments, not 200 flat operations: "add k" is one
operation with a number attached.

- Two small decisions instead of one large one: pick the family (about 24 choices), then the argument.
- Arguments can often be computed, not guessed: if every target value is the state value plus 3,
  then k is 3.

Proposed test: grow the language to about 100 and about 200 operations, flat against
family-plus-argument, with the same head-to-head as before.

## 3. The library as actions, with a learned guide

Study 5 used the mined library only as feature programs. Using it as actions is the classic route
(Exploration-Compression, DreamCoder). In study 2, macro-actions without a learned guide hurt. With
a learned guide they have not been tested.

## 4. Left over from study 3

- Look-ahead with a neural scorer on raw states.
- A tensor train in the loop language (`src/tt.py` is tied to 24 classes, and its cost grows with
  the number of inputs).

## 5. Loose ends inside the finished studies

- Study 4, test F1, was inconclusive in the loop language (difference -0.6 points, interval -2.0 to
  +0.8, against a -2 margin). A replication on new seeds would settle it.
- The neural loops of study 2 were not repeated on the study-5 pools.
- In study 5 the library arm and the random-sequence control end within noise of each other. More
  pools would be needed to say whether the learned library is worth anything at the end of the loop.

## 6. Parts of the original design that were never built

- Gated self-rewriting. The loop rebuilds its features, trees and library; it does not rewrite its
  own code.
- A tensor network inside the later studies. After study 2 showed the tensor train ties the neural
  net and the trees, the cheaper trees were used.

## 7. A limit that more experiments here cannot remove

Building features from the language works because the tasks are programs in a known language.
Images and audio come with no such vocabulary, and nothing in this project shows the approach
works there.
