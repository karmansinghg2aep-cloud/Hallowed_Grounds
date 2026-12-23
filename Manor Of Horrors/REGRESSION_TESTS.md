# Hallowed Grounds — Regression Checklist

Use this checklist after adding a feature so changes do not quietly break the rest of the game. Keep a separate save slot for testing; do not risk the save you use for playing.

## How to run this checklist

- **After every feature:** run the quick checks below, then the category checks for the code you changed.
- **Before sharing a build:** run every category once from a clean test save and verify the packaged build on the target computer.
- Record failures with the case ID, room or tape, difficulty, steps taken, and what happened. Mark a case **Blocked** when its setup is unavailable; do not count that as a pass.

## A. Quick checks — after every feature

| ID | Steps | Expected result |
|---|---|---|
| Q01 | Start the game from its normal launcher. | It opens without an error and reaches the title screen. |
| Q02 | Start a new test run, then move, jump, and run using the Controls screen bindings. | The player responds once per input; movement does not stick or freeze. |
| Q03 | Collect one ordinary item, then walk to the room exit after finding the key. | The item is collected once, the HUD updates, and the next room loads. |
| Q04 | Pause, resume, open the journal, close it, and resume play. | Each menu opens and closes; the game does not keep moving behind a paused menu. |
| Q05 | Die in a safe-to-repeat test room and choose retry/continue. | The game returns to a playable state; lives and room progress follow the existing rules. |
| Q06 | Quit and reopen the run from its save slot. | It loads the correct slot and restores the progress that should persist. |

## B. Controls, player, camera, and display

| ID | Steps | Expected result |
|---|---|---|
| P01 | Use left/right movement, jump, variable-height jump, run, and hide/leave a gap. | Each action works as described on the Controls screen; no action prevents the others from working afterward. |
| P02 | Move through a long scrolling room, including near both ends. | The player remains in view, the camera follows smoothly, and the view never exposes an empty edge. |
| P03 | Toggle fullscreen with F11, then toggle back. | The display fills the screen and returns to its prior windowed size without stretching or clipping the play area. |
| P04 | Open and close pause, journal, settings, and controls while in a room. | Menus remain readable and return to the same room and player position. |
| P05 | Run, stop, and wait for stamina to recover. | Stamina drains and recovers; movement remains responsive when tired. |

## C. Room flow and level geometry

| ID | Steps | Expected result |
|---|---|---|
| R01 | Enter an ordinary room, find its key, and reach its door. | The door stays locked before the key and opens after the key is collected. |
| R02 | Traverse a room with several platforms, gaps, traps, or crumble platforms. | Platforms and hazards have visible, reliable collision; falling or landing does not teleport the player. |
| R03 | Collect an item while a room transition or cutscene is starting. | The player remains at the correct position and the item is counted once. |
| R04 | Complete the final room of a tape and continue through the elevator transition. | The next tape/floor loads in order, with the expected transition and no broken save state. |
| R05 | Use the `<dev>` title and Tab in a test save. | Only a save with that title equipped can skip; ordinary saves cannot accidentally skip rooms. |

## D. Collectibles, titles, and shop

| ID | Steps | Expected result |
|---|---|---|
| C01 | Collect each relic type in a test run. | The relic HUD count changes immediately and never exceeds the displayed capacity. |
| C02 | Enter a boss room holding a relic and press R once. | One relic is spent, the boss opening effect appears, and the count decreases by one. |
| C03 | Collect story files, gold, batteries, keys, and charges where available. | Each pickup has the correct HUD or gameplay effect and cannot be collected repeatedly by standing on it. |
| C04 | Unlock and equip a title with a benefit. | The title appears in the HUD and its stated benefit activates; unequipping it removes that benefit. |
| C05 | Buy a shop item, leave the room, then reload the save. | Gold is charged once and bought items persist according to the run/save rules. |
| C06 | Use the final-room shop with too little gold and with enough gold. | An unaffordable item cannot be purchased; an affordable item is purchased once and its effect works. |

## E. Regular entities and attack animation

For each entity, observe at least one full approach/warning/attack/recovery cycle where that entity has those phases. Try again on Normal and Hard when its aiming rules differ.

| ID | Steps | Expected result |
|---|---|---|
| E01 | Observe the Patroller near and far from the player. | Its close-range reach pose is visible and does not change its patrol path or collision rules. |
| E02 | Wake the Chaser, then break its line of sight by hiding. | Its unfolding/chase pose is readable; it searches the last seen position and eventually gives up as designed. |
| E03 | Stay aligned with the Shooter until it fires. | The lens gives a clear windup/recoil cue; its shot direction follows the selected difficulty rules. |
| E04 | Let the Flyer begin its warning, then dive and recover. | It visibly braces, dives, and returns to its patrol height; hiding cancels the attack as designed. |
| E05 | Trigger the Lurker’s warning and lunge. | Its seam opens before the lunge and closes afterward; warning time and hit area remain fair. |
| E06 | Stand still beneath the Crawler until its warning begins, then move; repeat without moving. | Moving cancels its lock; staying still lets it drop; its warning and drop poses match those states. |
| E07 | Observe the Collector while it takes a loose coin. | The coin disappears once, its carried state is visible, and the Collector does not steal other items. |
| E08 | Trigger the Seamstress, Pressureman, and Index attacks. | Each has a distinct windup and attack pose that matches its danger zone; recovery returns to idle. |
| E09 | In a dark room, shine the flashlight on the Statue and then turn away. | Its eyes/cracks react to exposure; sustained exposure defeats it, while turning away lets it approach again. |
| E10 | Touch an entity that is meant to kill on contact. | The established damage/death rule applies once; animation polish does not change lethality. |

## F. Boss fights and cutscenes

| ID | Steps | Expected result |
|---|---|---|
| B01 | Enter each accessible boss room and wait through a complete attack cycle. | The boss animates through tell, attack, and recovery; the tell identifies the actual danger lane/area. |
| B02 | Evade each attack, then attack during its vulnerability opening. | Avoidance works with reasonable timing; damage is accepted only under the boss’s existing rules. |
| B03 | Use a relic during a boss encounter. | The relic effect matches the current boss, one charge is consumed, and the opening is visible. |
| B04 | Fight each boss through all phases, including a defeat. | Phase changes, health display, arena changes, defeat, and the next progression step all occur once. |
| B05 | Replay the unique cutscenes and transitions. | Each scene plays once at the correct trigger, does not return the player to spawn, and can be skipped or closed only as designed. |
| B06 | Fight the Guide or secret boss when unlocked. | Unlock requirements are respected, its special effects and phases run, and its reward/save flags persist. |

## G. Backgrounds, lighting, and visual readability

| ID | Steps | Expected result |
|---|---|---|
| V01 | Scroll through a long room while watching distant and middle wall details. | The depth layers drift at different rates smoothly; seams, empty bands, or sudden jumps do not appear. |
| V02 | Compare several rooms and tapes on the same floor. | Materials and damage vary by room, while the floor still reads as one mansion. |
| V03 | Enter a dark room and move through its full width. | Darkness covers the whole room; the flashlight reveals only its intended area and follows facing. |
| V04 | Trigger a warning flicker and enter a boss domain. | The warning is visible, boss-room static stays readable, and the boss health bar remains clear. |
| V05 | Watch enemy and boss attack animations at normal play speed. | Motion is smooth, body parts do not pop or detach, and the attack remains visually distinct from idle. |
| V06 | Observe foreground platforms and hazards over every background style. | The player, platforms, pickups, and hazard tells remain easy to distinguish from the art. |

## H. Journal, secrets, audio, and settings

| ID | Steps | Expected result |
|---|---|---|
| S01 | Open the journal and browse recovered records, entity entries, and the Guide page. | Pages match what has been found and can be navigated without losing room progress. |
| S02 | Find a normal secret panel and an ARCHIVIST-gated panel. | The normal panel opens under its usual conditions; the unlisted panel remains gated until ARCHIVIST is active. |
| S03 | Complete a secret-room or secret-boss unlock condition. | The title/reward or route unlocks once, persists correctly, and is explained by in-game feedback. |
| S04 | Change volume and difficulty, then restart the game. | Settings persist; sound changes with volume; difficulty changes only the intended challenge rules. |
| S05 | Play with sound muted and listen at normal volume. | Visual tells still communicate danger; audio cues are distinct and do not become painfully loud. |

## I. Build and release package

| ID | Steps | Expected result |
|---|---|---|
| D01 | Build a release using the project’s release process. | The build completes and launches without depending on files outside the package. |
| D02 | Check the packaged game on a clean install or another user account. | Required room, chapter, settings, journal, boss, texture, and sound data are present. |
| D03 | Start a new save and load a copied test save in the packaged build. | New and existing saves both load; packaged paths do not overwrite the source project. |
| D04 | Play through one ordinary room, one dark room, and one boss room in the package. | The packaged build behaves like the development build in these core cases. |
