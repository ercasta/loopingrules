# tutorial

Learn LoopingRules by doing. The tutorial is itself a LoopingRules model (design D26): lessons are data, operations present them and check your exercises, and controllers decide what happens next.

```bash
lr tutorial            # copies it to ./lr-tutorial and opens it on http://127.0.0.1:8765
```

Then tick **listen** and press **▶ Autopilot**. The tutorial talks to you in the Messages tab; you answer by editing the sheet and by applying operations from the row under the top bar:

| Operation | Effect |
|---|---|
| next lesson | moves on (on lessons without an exercise) |
| hint | a hint for the current lesson |
| skip the lesson | passes over the current lesson |

Lessons: triples and messages, adding a triple, properties and literals, links, shapes, operations, controllers, and (optionally) commands.

Files:
- `sheet.ttl`: the lessons and your progress (`tut:progress tut:current …`), as data;
- `model.ttl`: shapes, the tutorial's operations (present, hint, next, skip, one check per lesson), and the operations of your world, unlocked lesson by lesson;
- `controllers.ttl`: why the tutorial answers first, why autopilot waits for you, and the two greeting styles of lesson 6.

To start over, delete the `.lr/` folder.
