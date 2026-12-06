# M5: second game verdict (Lights Out against SPEC.md)

SPEC.md section 1 sets the test: "Success is judged on whether the second game is cheaper and faster than the first because the factory is reused. If game 2 costs as much as game 1, we built a Sokoban generator, not a factory." M5 asks for the reuse ratio, game-over-game cost, which `engine/` changes were forced and where the factory broke. This is that record, with the caveats.

## Numbers

| | Sokoban (pilot) | Lights Out | Reading |
|---|---|---|---|
| Builder runs for the first playable game | 6 | 4 | fewer pieces, simpler game |
| Builder cost for it | $0.030 | $0.019 | about 37% lower |
| Reviewer cost for it | $0.009 | about $0.01 (one review returned no text) | similar |
| Passed on first attempt | 3 of 6 | 1 of 4 | **not better** |
| Changes forced in `engine/` | (the engine was written for it) | 0 | reused as is |
| Changes forced in `factory/` | many (CI gate, whole-repo checks, reviewer context, empty-text guard) | 0 for the game; 2 config limits raised afterwards for hidden thinking tokens | reused as is |
| Game-specific code | 408 lines | 397 lines | same size: the game code is not reused, the engine and factory are |
| Reused unchanged | | engine 167 lines + the whole factory | |
| Human code fixes | 1 test by hand | 0 in the first build; 1 small fix in the bigger-boards run | better |
| Wall-clock, first builder PR to playable | about 3 h 45 min (14:36 to 18:22 UTC, including debugging the factory) | about 55 min from the judges PR to the merged game (00:26 to 01:20 UTC), after about 2 h of spec and tests written before | faster, but not a clean comparison |
| Human clicks per builder piece | 3 | 3 | unchanged |

## Verdict against the criterion

- **Cheaper in model money: yes, modestly** ($0.019 against $0.030), on a small, easier game.
- **Faster: probably yes**, mostly because the factory was not being debugged any more. Not measured cleanly.
- **Cheaper in human effort: not shown.** The spec, the 115 tests and their validation (a throwaway reference plus deliberately wrong versions) were written by hand, by the assistant in chat, and cost far more than the model calls. That step is the same size for every game until a planner automates it.
- **Reuse: real but partial.** The engine (`base`, `search`, `terminal`) and the whole factory were reused unchanged. Level pack loading, level checks and session code were written again by the builder because they live inside each game. The SPEC's `templates/game/` was never created, which is why they were not shared.

So: Lights Out shows the factory generalises, because no change to `engine/` or `factory/` was needed. It does not yet show that the second game is much cheaper where it counts, the human work of judges. Treat "cheaper and faster" as partly met, with a small sample and an easier game.

## Where the factory broke on game 2

- GitHub refused one builder-branch push (once; a re-run worked).
- The Reviewer returned no text on the large judges PR (hidden thinking tokens used the whole 4096-token limit); limit raised to 12000.
- One Reviewer false alarm (it saw the tree from before a merge).
- The cheap builder failed the same kind of precisely stated detail as in Sokoban (tie order for equal solutions, `ESC [ Z`), and a human had to finish it.

## What would change the verdict

A planner step that turns a one-sentence request into spec, tests and builder issues, validated automatically (reference solution plus deliberately wrong versions), with a shared game template, so that the pieces every game needs (levels loader, level check, session skeleton) are filled in rather than rewritten. Not built; recorded as the next piece.
