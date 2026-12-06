# Licence exception for closed games (draft, not in effect)

**Status: draft for 5zorro's approval. Not in effect.** `LICENSE` is unchanged. The project is
AGPL-3.0-or-later with no added permission until 5zorro approves a text and its notice is added
to the files it covers. **This is not legal advice.** The AI-LLM drafted it with the project's
game-modding expert, working from the licence texts and the FSF's licence FAQ only. No court
ruling, lawyer or game's end-user licence was read. A fresh reviewer then checked it against the
AGPL text, and its findings were applied (see "How this draft was checked").

Why it exists: on 2026-12-05 5zorro decided (`docs/host-interface.md` section 9, row H1-l) that
the core may run inside a closed game. Their words: "This can run inside a closed game as a separate mod, (but not as part of the closed source)".
That decision called for an expert consult and a review of the cases where it applies and where
it doesn't. This file holds that case list and the proposed text.

## Terms

- **AGPL:** the GNU Affero General Public License, version 3 (the repo's `LICENSE`).
- **Section 7 permission:** an extra permission added on top of the AGPL. The AGPL's section 7
  allows this. Only the copyright holders can grant one, and anyone who passes on a copy may remove
  it.
- **Convey:** give copies to other people.
- **Combine:** link, load or run together so that the result is one program.
- **Corresponding Source:** the AGPL's term (section 1) for all the source needed to build and run
  a work. Section 6 requires it when you convey binaries, and section 13 requires it for users who
  reach a modified version over a network.
- **Core:** the native C++ library in `core/`. The **Interface** is its C interface,
  `core/include/tf_core.h`.
- **Adapter:** the code that joins the core to one game, through that game's own mod or plug-in
  interface (for 4D Miner, 4DModLoader and `4dm.h`).
- **Static link:** the core is built into the game's own executable. **Dynamic load:** the core
  stays its own library file, and the game loads it at run time.

## Proposed text

> **Additional permission under GNU AGPL version 3, section 7 (closed games)**
>
> *Definitions.* "Covered Files": the files of Tesseract Folk that carry a notice pointing to this
> permission (the native core and its adapters, with their build files). The Python prototype in
> `sim/` is not covered. "Core": the program built from the Covered Files. "Interface": the C
> interface declared in the Core's header files, as published by the copyright holders or as
> changed in a modified Core conveyed under (b), whether called in the same process or carried
> between processes on the same or another machine. "Closed Game": a game, together with any mod
> loader, script extender or engine runtime used to run it, that is not itself licensed under
> the GNU GPL version 3 or the GNU AGPL version 3, and that you convey or run under terms of your
> choice. "Separate Mod":
> the Core, modified or not, built as one or more shared libraries or executables of its own.
> Its Core part talks to other code only through the Interface. Its adapters talk to the Closed
> Game only through that game's published mod or plug-in interface.
>
> *Permission.* If you combine the Core with a Closed Game, the copyright holders of the Covered
> Files give you additional permission to convey the resulting work, and to run it over a
> network, with the Closed Game under terms of your choice, provided that:
> (a) the Core remains a Separate Mod;
> (b) the Core, and every change to it, is conveyed under the GNU AGPL version 3 or later, with
> its Corresponding Source, and section 13 applies to modified versions of the Core;
> (c) you do not prevent, by technical or legal means, a recipient from replacing the Core with
> another build of it, including a modified one. Examples are signature or hash checks that
> reject a rebuilt Core, anti-cheat that blocks it, and terms that forbid it. Where replacement is
> prevented, this permission does not apply;
> (d) this permission does not extend to any other work under the GNU GPL or AGPL that the Separate
> Mod links with (for example a mod loader or its headers). Their own licences apply.
>
> *Scope of source.* For this permission and for sections 6 and 13, the Corresponding Source you
> must offer is the Core's, together with the source of any GNU GPL or AGPL work it links with.
> It is never the Closed Game's.
>
> *Headers.* You may include the Interface's header files in the Closed Game's code, or copy
> their declarations into bindings, under terms of your choice. That code does not become a
> modification of the Core.
>
> *Versions.* This permission applies whichever version of the GNU AGPL (3 or later) you use the
> Core under. Section numbers refer to the GNU AGPL version 3. Anyone who conveys a copy may
> remove this permission (section 7). If you modify the Core, you may extend this permission to
> your version, but you are not obliged to.
>
> This text is not legal advice.

It is modelled on three primary texts, read on 2026-12-05 by the expert:
- the FSF's template for section 7 permissions, in the GNU licence FAQ,
  <https://www.gnu.org/licenses/gpl-faq.html>;
- the GNU Classpath exception's "independent module" idea and its sentence "you may extend this
  exception to your version", <https://www.gnu.org/software/classpath/license.html>;
- Skyrim Community Shaders' `EXCEPTIONS.md`,
  <https://raw.githubusercontent.com/community-shaders/skyrim-community-shaders/dev/EXCEPTIONS.md>.

The GCC Runtime Library Exception was not read.

How "not as part of the closed source" is enforced: 5zorro's words can be read two ways.
1. The core's source never becomes closed: conditions (b) and the scope of source.
2. The core never merges into the game's executable: conditions (a) and (c).

The text enforces both, with one test: **the recipient can really replace the core with another
build**, a modified one included. Reading 1 alone would also allow static linking (case 3).

## Cases: where it applies and where not

The column "Settled by the line?" asks whether 5zorro's line (a separate mod, but not as part of
the closed source; quoted at the top) decides the case by itself. Source labels:
- **AGPL:** the repo's `LICENSE`.
- **FAQ:** the GNU licence FAQ (link above).
- **model:** the AI-LLM's reasoning, untested.
- Other sources are linked in their rows.

| # | Case | Permission | Why | Source | Settled by the line? |
|---|---|---|---|---|---|
| 1 | The core as a library file that a mod loader puts into a closed game (4DModLoader, SKSE) | **applies** (the main case) | The FAQ counts a dynamically linked plug-in and its host as one program, and a GPL plug-in for a closed program needs an exception from its copyright holders. A closed loader counts as part of the Closed Game; a GPL loader such as 4DModLoader stays under its own licence (condition (d), case 8). | FAQ (primary) | yes |
| 2 | An adapter that includes the game's or loader's headers (`4dm.h`; a closed loader's) | **covers our code; a closed loader's headers count as part of the Closed Game** | `4dm.h` is plain GPL-3.0 with no exception ([its LICENSE](https://raw.githubusercontent.com/4D-Modding/4dm.h/main/LICENSE)), so condition (d) leaves it to its own licence. AGPL section 13 lets our code combine with GPL-3.0 code. Which loaders are closed (SKSE's licence, for one) was not checked (model). | AGPL; primary (`4dm.h`); model | no (question 7) |
| 3 | The game's developer statically links the core into the executable | **does not apply** | The core is no longer a part the user can replace. | model | yes, by reading 2 |
| 4 | The core is shipped in a closed game's installer as its own file, with source offered | **applies** if the user can replace the file | Same as case 1. The AGPL's source duties stay. | AGPL; model | partly (question 1) |
| 5 | A closed fork of the core | **does not apply** | Changes to the core stay AGPL (condition (b)). | AGPL | yes |
| 6 | A closed game talks to the core over a pipe or socket | **usually not needed, but covered** | The FAQ calls such programs "normally separate", unless the exchange is "intimate enough". A per-tick exchange of arrays may count as intimate (model). The Interface definition covers calls between processes. | FAQ | yes |
| 7 | A hosted multiplayer server runs a modified core | **section 13 still applies, to the core only** | Players who reach the modified core over a network must be offered its source. The scope clause keeps the game's server code out of that offer. | AGPL | yes |
| 8 | `4dm.h` and 4DModLoader themselves (GPL-3.0) | **not ours to grant** | Only their copyright holders can add an exception. | FAQ; [4DModLoader](https://github.com/4D-Modding/4DModLoader) | no (question 7) |
| 9 | Consoles, and stores whose terms add restrictions | **does not apply** | AGPL section 10 bans further restrictions, and section 6 requires installation information on consumer devices. Xbox mods may not contain executables ([XR-018](https://learn.microsoft.com/en-us/gaming/gdk/_content/gc/policies/XR/xr018)). Condition (c) fails there. | AGPL; primary | no (question 2) |
| 10 | A Godot GDExtension in a closed Godot game | **applies** | A dynamically loaded library through Godot's own interface ([Godot docs](https://docs.godotengine.org/en/stable/tutorials/scripting/cpp/about_godot_cpp.html)). The project's open Godot viewer doesn't need the permission. | primary | yes |
| 11 | A Unity plug-in: desktop / mobile and web | **applies** / **does not apply** | Unity loads native plug-ins on desktop. Mobile and web need static libraries, which is case 3 ([Unity manual](https://docs.unity.com/en-us/engine/current/manual/programming-environment/plug-ins/native/overview)). | primary; model | via case 3 |
| 12 | An Unreal plugin | **applies** as a separate library; case 3 if built into one executable | Shipping builds are often one executable (model, not checked). Epic's terms on copyleft code were not read ([Unreal plugins](https://dev.epicgames.com/documentation/en-us/unreal-engine/plugins-in-unreal-engine)). | primary; model | via case 3 |
| 13 | Minecraft Java through JNI (Java's interface to native code) | **applies** | The native library is loaded dynamically. | model | yes |
| 14 | Outside contributions | **only if contributors grant it too** | Under section 7, a permission that covers only part of the code leaves the whole program under the plain AGPL. Contributions to the Covered Files must come under the AGPL plus the permission. Contributions to `sim/` stay AGPL-only but must allow porting into the core under the permission. | AGPL; model | no (question 4) |
| 15 | "-or-later" | **written into the text** | The permission names AGPL version 3's sections and holds under later versions. Anyone who conveys a copy may remove it (section 7). | AGPL | no |
| 16 | Asset-only mods (textures, settings, brain files without core code) | **not needed** | Nothing is linked. | model | n/a |
| 17 | The game's developer bundles the mod officially | **applies** if the core stays a separate, replaceable file (case 4) | | model | no (question 1) |
| 18 | The Python prototype `sim/` | **not covered** (proposed): stays AGPL-only, except for porting (case 14) | The AI-LLM's proposal: 5zorro's words cover the core running in a closed game and don't mention `sim/`. | model | no (question 10) |
| 19 | The Interface's header compiled into the closed game's code, or copied into bindings (Unity, Godot) | **applies** (the Headers clause) | Every host compiles the header's declarations. Without the clause, closed code that includes the header could be read as part of the core. | model | no |
| 20 | Anti-cheat that blocks unsigned libraries; signed or notarized app bundles (macOS); a game that checks the library's hash | **does not apply** while replacement is prevented | Condition (c). A user-signable file, or a game that loads any build, passes. Steam Deck is an ordinary Linux system, so the file can be replaced there. | model | yes, by reading 2 |
| 21 | A closed mod loader or script extender that injects the core | **applies** | It is part of the Closed Game by definition. | model | yes |
| 22 | A closed third-party mod (not the game) that links the core | **does not apply** (as drafted) | A mod is not a Closed Game. Whether to cover it is question 8. | model | no (question 8) |
| 23 | A mod for an open game under the GPL or AGPL version 3 | **not needed** | Such a game is not a Closed Game. The AGPL's section 13 allows combining with GPL-3.0 code. | AGPL | n/a |
| 24 | A game under another licence (GPL-2.0-only, MIT, MPL, dual-licensed) | **applies** | "Closed Game" means any game not itself under the GPL or AGPL version 3 that you convey on terms of your choice. That includes a GPL-2.0-only game, which could not use the AGPL core otherwise. | model | no |
| 25 | Game editors, the game's own closed dedicated server, closed non-game tools | editor and server: **apply** (part of the game); non-game tools: **do not apply** | Whether "game" should stretch further is question 5. | model | no (question 5) |
| 26 | A mod author who ships binaries only, through a mod site | **source still owed** | AGPL section 6: the core's Corresponding Source (scope clause), for example a source link on the mod page. | AGPL | yes |
| 27 | Brain and snapshot files shipped with the core, or a closed game's own brains | **open** | No licence is set for data files yet (question 9). | model | no |

## Open questions for 5zorro (the expert's recommendation first)

1. **May a closed game's own developer ship the core** (cases 4, 17)? Yes, if it stays a separate
   mod. Trade-off: wider use, but less reason for anyone to buy a paid licence later.
2. **Static linking and consoles** (cases 3, 9, 11, 12)? Not covered. Offer a separate paid
   licence instead. Trade-off: this excludes Unity mobile and web, single-executable Unreal
   builds, and consoles.
3. **Do modified cores keep the permission?** Yes, as long as their source is offered (the text
   does this). The modifier may drop it. Trade-off: game-specific forks stay legal, and a modified
   core can ship in a closed game.
4. **Who are the copyright holders today, and what do contributors sign?**
   - The README says "Copyright (C) 2026 5zorro". The git history has one author, 5zorro
     (measured: `git log`, 351 commits, 2026-12-05), and no outside pull request has been
     accepted.
   - Most of the code was written by the AI-LLM. How far AI-written code is protected by
     copyright is unsettled (general knowledge, not checked).
   - Recommendation: grant the permission as the sole holder. Before any outside pull request,
     set contributor terms: AGPL plus the permission for the Covered Files, and AGPL-only for
     `sim/` with consent to port into the core (case 14).
5. **Games only, or any closed program?** Games, as 5zorro said, with the game's editor and
   dedicated server counting as part of it. Trade-off: "game" is fuzzy at the edges, but keeping
   it narrow leaves other closed uses to a paid licence.
6. **Do adapters carry the permission?** Yes, for the code the project writes. The 4D Miner
   adapter also contains `4dm.h`'s GPL-3.0 code, so it also needs question 7.
7. **Ask 4D-Modding** (the maintainers of 4DModLoader and `4dm.h`) whether linking `4dm.h` into
   the closed game is allowed. This is an outward action, so it is 5zorro's call. The expert's
   prediction: they will say mods for the closed game are the intended use, and that there is no
   written exception.
8. **Closed third-party mods that link the core** (case 22): cover them, or leave them out?
   Recommendation (the AI-LLM's, from the review): leave them out for now. Trade-off: modders may
   assume they're covered, so the README must say they aren't.
9. **Data files** (case 27): which licence do shipped brain and snapshot files carry?
   Recommendation (the AI-LLM's): the same as the core plus the permission, so a closed game can
   ship the project's brains. Trade-off: a permissive licence (for example CC0) is simpler, but
   gives up copyleft on trained brains.
10. **Is `sim/` covered?** (case 18). The AI-LLM's proposal: no; `sim/` stays AGPL-only, and its code
   may be ported into the core under the permission (case 14). Trade-off: a closed game can't embed
   the Python prototype; the core is the only route.

## Risks in the wording

- **A.** "Not part of the closed source" has two readings (see above). The text enforces both.
- **B.** "Closed game" is defined by its licence and by who conveys it. A closed simulation tool
  that calls itself a game is an edge case (question 5).
- **C.** "Mod" suggests a third party. Whether the game's developer may ship the core is
  question 1.
- **D.** For the first target the permission is necessary but not enough: `4dm.h` is plain
  GPL-3.0 with no exception. This is the biggest risk (question 7).
- **E.** The replaceability test (condition (c)) can fail after shipping, for example when a game
  adds anti-cheat later. The permission then lapses for that game.

## How this draft was checked

On 2026-12-05 the game-modding expert gave the first case list (cases 1-18) and the first text.
A fresh reviewer, who had not seen the consult, then read the text against the AGPL's sections
0, 1, 7, 10 and 13, the FAQ and the Classpath page.

Its must-fix findings, and the fix for each:
- The adapters failed the "only through the Interface" test, so the main case failed. Fix: the
  Separate Mod definition now lets adapters use the game's own mod interface.
- Corresponding Source was not scoped. Fix: the scope clause.
- "The recipient can replace" was undefined. Fix: condition (c) and case 20.
- Header inclusion was not covered. Fix: the Headers clause and case 19.
- Closed loaders were missing. Fix: the Closed Game definition and case 21.
- Closed mods were missing. Fix: case 22 and question 8.

Its other findings, and the fix for each:
- The term "Program" clashed with the AGPL's own term. Fix: renamed to Covered Files and Core.
- Other licences were handled badly. Fix: case 24.
- The Interface versions were open-ended. Fix: limited to published versions or a modified core
  under (b).
- Case 14 contradicted case 18. Fix: they are reconciled.
- Which files carry the notice was unclear. Fix: the approval step below.
- Mod authors' duties were missing. Fix: case 26.
- Data files had no rule. Fix: question 9.
- Removal was misdescribed. Fix: the Versions clause.
- Sources pointed at notes outside the repo. Fix: links inline.
- Some terms were undefined. Fix: the Terms list.

The reviewer found these fine as first drafted:
- static linking is excluded consistently;
- closed forks are excluded;
- condition (d) is a limit on the permission, not a further restriction under section 10.

A second, code-wide review the same day (the relay's precompact review) found and fixed: a GPL-3.0 game
counted as a Closed Game (now excluded, matching case 23); case 1 calling 4DModLoader part of the Closed
Game (it is GPL, case 8); `sim/`'s exclusion credited to 5zorro (it is a proposal, question 10); and a
paraphrase quoted as 5zorro's words. The revised text has had no full legal-style re-review since.

## What happens on approval

5zorro approves or changes the text and answers the questions. Then one commit does all of this:
- adds `EXCEPTIONS.md` at the repo root, with the approved text;
- adds a notice pointing to it at the top of every Covered File: everything under `core/`
  (sources, headers, build files, tests, tools, fuzz harness) and under every adapter folder,
  including future ones;
- adds the contributor terms (question 4) to the README, and a line saying that closed
  third-party mods are not covered, if question 8 stays "no";
- leaves `sim/` as it is (if question 10 is answered "not covered").

`docs/host-interface.md` section 7 already points here.

Until then nothing outward changes.
