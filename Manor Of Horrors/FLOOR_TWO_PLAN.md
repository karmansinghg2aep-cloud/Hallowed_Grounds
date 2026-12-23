# Hallowed Grounds — Floor Two Plan

## Direction

Floor Two is **the service level beneath the manor**. It is still the same house: the player moves through staff corridors, laundry rooms, pantry passages, boiler spaces, records storage, and the service lift. Its architecture should stay coherent from Room 54 to Room 100. Rooms can become more damaged and impossible as the player descends, but should not turn into unrelated biomes.

Art production comes after the room layout and mechanics are settled. For now, keep Floor One's art and lore intact; later recordings can make the same mansion feel more worn without replacing its identity.

## Room count and structure

The current project has 53 rooms. To end the complete game at Room 100, Floor Two therefore contains **47 rooms: 54–100**. This preserves the existing Floor One instead of renumbering saved rooms and existing secrets.

| Rooms | Tape / section | Story and play purpose |
|---|---|---|
| 54–62 | Maintenance Access | The lift opens below the known mansion. Teach pipe-valve hazards and reveal that staff were told the recordings were routine fire and safety inspections. Boss at 62: **The Porter**, who controls service doors and moves between them. |
| 63–72 | Laundry and Linen | Show how clothing and personal effects were sorted after each test. Introduce **The Laundress**, who marks a strip of floor with a hanging sheet, then sweeps it after a clear warning. Boss at 72. |
| 73–81 | Boiler Passage | Heat, steam, and pressure become the main room hazards. Reveal that the house's machinery was used to synchronize the tapes and erase gaps between attempts. Boss at 81: **The Stoker**, who vents steam in announced lanes and must be baited into cooling its core. |
| 82–91 | Records Cage | The player finds that the Guide's voice is assembled from residents and past subjects. Introduce **The Index**, which copies a room's platforms or danger markers one beat late; the player can use its delay to cross safely. Boss at 91. |
| 92–100 | The Original Route | The service architecture gives way to the first recorded route, reconstructed from the protagonist's own footage. Finish the reconstructed route without adding a named identity choice. Final boss at 100: **The Original**, the earliest incomplete copy that wants the player to remain and keep the loop alive. |

These labels are working names. Each section remains a service area within one underground mansion floor, not a separate world or visual biome.

## Lore arc

Floor One does not need lore removed. After the Record is defeated in Room 53, the service lift opens. A short cutscene shows the hooded player step inside, the doors close, and the floor indicator descend to the maintenance level. There is no choice scene at this transition.

Floor Two adds three pieces of context:

1. The staff thought they were maintaining a fire-drill and memory-recovery system; most never understood that it was copying people.
2. The Guide is a composite voice. Its reassuring instructions come from residents and subjects who tried to help, then were edited into the Program's directions.
3. The earliest route is reconstructed from footage without assigning the protagonist a named identity. The Room 100 ending closes the route without a Subject Zero choice scene.

The Keeper is a former house steward who learned to move through the service passages. They help because they recognize the protagonist's route and want the next attempt to end differently. Keep their identity ambiguous until the later Floor Two tapes; do not make them secretly hostile just to force a twist.

## General monster roster

Floor Two should have a small, learnable roster. The new threats represent the staff and routines that kept the copied mansion running. Bring back only a few familiar Floor One entities so the descent feels connected; introduce each new threat alone before combining it with anything else.

### Returning threats

- **The Walker** can reappear in maintenance corridors as a predictable patrol. It reminds the player that Floor One's recorded escape responses are still present below.
- **The Unmoored** can return in dark service rooms. Keep its existing flashlight rule and fatal touch; do not make it more durable just because the floor is later.
- **The Copy** remains a rare variation of an existing creature. Its pale ring still signals that one of its movement or timing rules has changed.

Do not reuse every Floor One entity in every section. The chaser, shooter, and patroller should appear sparingly so the four new mechanics have room to register.

### New regular enemies

| Name | First use | Lore, tell, and behavior | Fair counter |
|---|---:|---|---|
| **The Seamstress** | Rooms 63–72 | A former laundry worker whose hands and sleeves are threaded together with strips of numbered linen. It fixes a red thread to a floor lane; the thread pulls taut and the sheet sweeps that marked lane. | Leave the marked lane before the sweep. The cloth stays down briefly, making a clear crossing window. It never changes aim after the warning begins. |
| **The Pressure Man** | Rooms 73–81 | A boiler operator fused into a brass pipe junction. A pressure gauge climbs into the red and a rising hiss identifies which vent will erupt. | Move out of the marked vent lane before the burst. The steam cuts off for a short interval, so the player can cross or pass the body. |
| **The Index** | Rooms 82–91 | A filing cabinet on jointed legs, filled with cards for rooms that no longer exist. A paper-feed animation records the player's location, then stamps a danger mark onto that saved position after a delay. | Move after the location is recorded and before the stamp lands. Its mark never tracks the player once the paper starts feeding, so it can be baited away from the route. |
| **The Collector** | Rooms 54–62 | A rattling linen cart with a locked brass drawer and long fingers under its canvas cover. It ignores the player and rolls toward loose gold tokens; when it reaches one, it hides the token in its drawer. | Keep it away from the tokens or jump onto its closed drawer to make it spill what it stole and retreat briefly. Side contact still hurts, so recovering a coin takes a deliberate approach. It never steals gold already collected into the HUD. |

### Boss relationship

The bosses can extend the regular enemies' rules without replacing them with unrelated attacks: **The Porter** controls a sequence of service doors; **The Laundress** coordinates multiple sheet sweeps; **The Stoker** controls several pressure vents; and **The Index** stamps more than one recorded location. These are boss versions of familiar tells, with longer patterns and clear recovery windows. The Original remains the final encounter at Room 100.

Each regular enemy should have a visible tell, stable timing, and a counter the player can use without an item. Avoid unavoidable contact damage, tracking attacks after their warning, and stacking two new enemy mechanics in a room before each has been taught separately. Introduce the Collector alongside only one token at first, so the player can learn that it threatens loose gold rather than health or the saved currency total.

## Build order

1. The Room 53 lift transition and five Floor Two tape records are implemented.
2. Rooms 54–100 use the existing scrolling, collision, pickup, and save systems.
3. The Collector, Seamstress, Pressure Man, and Index have working behavior and appear in tutorial rooms before later combinations.
4. Rooms 62, 72, 81, 91, and 100 have boss encounters, with the Room 100 completion leading directly to the ending and credits.
5. The service-floor backgrounds replace the mansion windows with pipes, laundry lines, boiler fittings, and records shelving. Art can be polished after playtesting.

## Scope guardrails

- Preserve Rooms 1–53, their numbering, and existing saves.
- Keep Floor Two visually part of the manor's service level from start to finish.
- Introduce one new hazard or enemy at a time before combining them.
- Keep attacks telegraphed and readable; the floor should become tense through pressure and choices, not unavoidable hits.
- Do not make the final identity reveal depend on a specific real-world name or face unless the player has chosen that reveal.
