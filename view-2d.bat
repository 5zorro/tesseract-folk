@echo off
rem Launcher for the 2D viewer (scripts/view.py): asks for each setting, Enter keeps the
rem default shown in [brackets], then opens the window. Double-click it, or run it from cmd.
rem An empty answer leaves the option out, so view.py's own default applies (python scripts\view.py
rem --help); only the pool, entry and seed have the launcher's own defaults.
setlocal EnableExtensions
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
set "SCALEDEF="
set "WATCH="
rem The chime with G2b's 12-tick scripted buffer (MR3 "G2b"): sandbox preset 4 and problem case 12.
set "CHIMEBUF=sandbox_chime=true,sandbox_chime_delay=2,sandbox_task_ticks=4,sandbox_chime_memory=12"
if not exist "%PY%" (
    echo No virtual environment at %PY%. Create it first: python -m venv .venv
    echo then: .venv\Scripts\pip install -r requirements.txt
    goto :end
)

echo.
echo  Tesseract Folk: 2D viewer
echo  =========================
echo  Press Enter to keep the default in [brackets].
echo.
echo  World:
echo    1  sandbox    occupations with sandbox duties (O5's world)
echo    2  zero-food  item Z's zero-food world (workers live on wages)
echo    3  plain      default rules, random brains (no pools needed)
echo    4  load       a saved snapshot folder
echo    5  problems   the brains and maps that failed or surprised, with what to watch for
set "W=1"
set /p "W=  Choose [1]: "
if "%W%"=="2" goto :zerofood
if "%W%"=="3" goto :plain
if "%W%"=="4" goto :load
if "%W%"=="5" goto :problems
if not "%W%"=="1" (echo  Not a choice: %W% & goto :end)

:sandbox
set "WORLD=sandbox"
echo.
echo  Brains (every founder runs one entry of this pool):
echo    1  g2a-best-2d          random-seed brains that learned to do jobs, task visible (G2a)
echo    2  z3-best-2d           warm zero-food workers (Z3's hall)
echo    3  g2b-learned-best-2d  chime world, learned memory (G2b arm 1)
echo    4  g2b-buffer-best-2d   chime world, scripted chime buffer (G2b arm 2)
echo    5  g2a-effort-best-2d   job-doers trained with press effort 1.0 (card G2-a option a)
echo    6  g2a-effort05-best-2d job-doers trained with press effort 0.5 (MR3 "Smaller effort")
echo    7  other                type a pool folder under snapshots\
set "P=1"
set /p "P=  Choose [1]: "
:preset
rem Each preset adds the rules its pool was trained in (view.py --add, on top of the world's own):
rem docs/plan-memory-reaction.md MR3 "G2b" and "Option a: effort". Pools don't record their rules yet.
set "EXTRA="
set "POOL="
if "%P%"=="1" set "POOL=g2a-best-2d"
if "%P%"=="2" set "POOL=z3-best-2d"
if "%P%"=="3" (set "POOL=g2b-learned-best-2d" & set "EXTRA=sandbox_chime=true,sandbox_chime_delay=2,sandbox_task_ticks=4")
if "%P%"=="4" (set "POOL=g2b-buffer-best-2d" & set "EXTRA=%CHIMEBUF%")
if "%P%"=="5" (set "POOL=g2a-effort-best-2d" & set "EXTRA=sandbox_effort=1.0")
if "%P%"=="6" (set "POOL=g2a-effort05-best-2d" & set "EXTRA=sandbox_effort=0.5")
if "%P%"=="7" set /p "POOL=  Pool folder name: "
if "%P%"=="7" if not defined POOL (echo  No pool folder given. & goto :end)
if not defined POOL (echo  Not a choice: %P% & goto :end)
goto :common

:problems
rem Each case opens with the rules it was measured under; WATCH says what to look for and where the
rem numbers come from. The numbers are copies (as of 2026-12-05): the named source is the one to trust.
rem The "taught:" lines summarise the plans named in each WATCH (2026-12-06); the plans are the source.
rem Cases 9-12 and case 7's 81 percent were copied 2026-12-07 from the relay's results (named in each WATCH).
rem The runs\ files the rem lines below cite are local only (runs/ is not in git); the plans are public.
echo.
echo  Problem cases: brains and maps that failed or surprised, opened with the rules they were measured
echo  under. The numbers are means over many worlds; one world (entry 0, seed 0) may differ: try others.
echo  Under each case: what its brains were being taught, or what the case tests.
echo    1  spam pressers      g2a-best-2d: do jobs, but press sandbox almost everywhere
echo                         taught: on shift, go to the station with an open task and press there
echo    2  deaf to the chime  g2b-learned-best-2d: learned memory, ignores the chime
echo                         taught: hear which station the chime names, remember it, go there before its task opens
echo    3  deaf to the chime  g2b-buffer-best-2d: a scripted memory buffer, still ignores it
echo                         taught: the same, but a script does the remembering; the brain only has to use it
echo    4  effort 1.0         g2a-effort-best-2d: past the threshold, jobs fall
echo                         taught: press only where it pays, when every press costs hunger (full cost)
echo    5  effort 0.5         g2a-effort05-best-2d: the safe side of the threshold
echo                         taught: the same at half the cost per press
echo    6  border wall        z3-best-2d at hunger x0.6: founders' collapses rise 1.5x
echo                         tests, no training: workers raised in an open wrap-around world meet an edge;
echo                         can they still get to work and stay fed without bumping it?
echo    7  rooms              z3-best-2d at hunger x0.6: founders' collapses rise 1.8x
echo                         tests, no training: the same workers in two rooms joined by a one-cell door;
echo                         can they cross through the door? (try extra rules wall_door_width=5: the numbers are a 1-cell door's)
echo    9  walking down       g2a-effort05-best-2d in the loiter world: off shift, 0.90 of moves go one way
echo                         tests, no training: the brains bred before the loiter world (case 5's), in it
echo   10  half loiter        lw-c6-best-2d: one-way walking halved, but they overshoot into the area
echo                         taught: off shift, wait within 8 steps of the next shift's place, outside its work area
echo   11  breeders           e1-border-best-2d at hunger x0.6: trained with a border, bred to mate
echo                         taught: get to work and stay fed in a world with a border; selection kept breeders instead (kept: item WS trains walls with breeding on; this is the escape to beat)
echo   12  chime, costly      g3-buffer-best-2d: every press costs hunger, the chime still goes unheard
echo                         taught: case 3's chime and buffer, but every press costs hunger (effort 0.5)
echo   13  three tasks        g2a-effort05-best-2d at hunger x0.3: each worker's own countdown, count-up and filler
echo                         tests, no training: the task world before training; click a worker to see its tasks
echo   14  two timers         the same, countdown and count-up only: press before a deadline vs on an exact tick
echo                         tests, no training: one task per worker, the count-up beside the countdown
echo   15  filler             the same, countdown and filler only: an always-ready task that pays a little
echo                         tests, no training: does anyone use the filler between countdowns?
echo   16  direction unused   tl-gym-2d-s2x16b in the TL world: task-trained, yet they don't walk to the shown station
echo                         taught: case 13's tasks, gym-trained on the countdown (item TL); do they go to the diamond, or stay on the post's cell?
echo   17  wander, not aim    dg-easy-gym-2d: case 16's brains after 8 generations scored on the far station only
echo                         taught: 20-tick tasks, walked in by script, the post fixed, presses free (item G3); they wander when a task opens, not head for it
echo  The decisions on these are relay Shelf cards LW-a (9, 10), E1-a (11, decided: item WS), G3-a (12), T1-a and E1-b (6, 7), O5s-a (13-15), G3-b (16, 17): relay\shelf.md.
echo  Case 8 was removed when solved (2026-12-09).
set "C=1"
set /p "C=  Choose [1]: "
set "WORLD=sandbox"
set "P="
if "%C%"=="1" (set "P=1" & set "WATCH=magenta = pressed sandbox; the sim refuses a press off the task's station or with no task open. Measured: only 6-18 percent of presses are on a station. Source: plan-memory-reaction MR3, Check e")
if "%C%"=="2" (set "P=3" & set "WATCH=the chime names a station for one tick; its task opens 2 ticks later. Measured: no brain goes to the named station. Source: MR3, G2b")
if "%C%"=="3" (set "P=4" & set "WATCH=the chime is held in a 12-tick scripted buffer the brain reads. Measured: still no brain uses it. Source: MR3, G2b")
if "%C%"=="4" (set "P=5" & set "WATCH=every press costs hunger. Measured: jobs score 0.33, mean of rounds 1-5; about 1,100 refused presses per race world. Source: MR3, Smaller effort")
if "%C%"=="5" (set "P=6" & set "WATCH=effort 0.5. Measured: jobs score 0.45, mean of rounds 1-5; about 2,430 refused presses per race world. Source: MR3, Smaller effort")
if "%C%"=="6" (set "WATCH=red = collapsed. The border ends the wrap-around, but the brains' directions still point the wrap way; the posts' walk goes around walls since card E1-b. Measured: founders' collapses per 1,000 founder-ticks 1.48 vs 0.99 with no walls; 8.01 with the old straight walk, extra rule walk_around_walls=false. Source: plan-sidescroller rung 1, cards T1-a and E1-b" & goto :walls)
if "%C%"=="7" (set "WATCH=red = collapsed. The posts' walk goes around walls since card E1-b; what is left is the brains' own bumps and the door. Measured, outhouses on: founders' collapses per 1,000 founder-ticks 1.80 vs 0.99 with no walls; 9.46 with the old straight walk, extra rule walk_around_walls=false. Source: plan-sidescroller rung 1, WL step 0 and the walk around walls; cards T1-a and E1-b" & goto :walls)
if "%C%"=="9" (set "POOL=g2a-effort05-best-2d" & set "WATCH=white square = a post; it jumps to its next place when its shift ends. Off shift, a post holder is hurt more than 8 steps from that place and also inside its work area; the band between is safe. Hurt NPCs turn blue, whatever hurt them. Measured over 20 entries x 4 seeds: 0.90 of off-shift moves go one way; off-shift time 0.80 far, 0.16 in the band, 0.04 in the area. Source: plan-occupations O5L, LW6" & goto :loiter)
if "%C%"=="10" (set "POOL=lw-c6-best-2d" & set "WATCH=compare with case 9, same world. Measured: 0.45 of off-shift moves go one way; off-shift time 0.55 far, 0.27 in the band, 0.18 in the area: they head for the next place but don't stop at the area's edge. Source: plan-occupations O5L, LW6; card LW-a" & goto :loiter)
if "%C%"=="11" (set "WATCH=click an NPC: its last actions show mate often, though less often than the number below, which counts what the brains chose; the panel shows what was done after reflexes and the posts' walk. Measured in this world, no walls at x0.6: founders choose mate on 282 of every 1,000 ticks, against 14 for Z3's hall, the brains of cases 6 and 7, and have 3.75 vs 0.57 children per 1,000 ticks. Source: plan-sidescroller rung 1, E1; card E1-a" & goto :breeders)
if "%C%"=="12" (set "WATCH=the chime names a station; its task opens 2 ticks later; a 12-tick buffer holds the name; magenta = pressed sandbox, and each press costs hunger. Measured: no chime skill, a lift of -0.002 at delay 2 in the G1 gym, not this world; tasks done per task opened fell from 0.42 to 0.19 over the 6 rounds. Source: plan-memory-reaction MR3, G3; card G3-a" & goto :chime)
if "%C%"=="13" (set "GYM=three" & set "WATCH=click a worker: the stations show its own tasks and the panel names them. Orange diamond = its countdown, press there before the bar runs out; teal ring = its count-up, press on the exact tick, earlier spoils it; green square = the filler, a press pays a little, then it waits. Nobody clicked: the numbers count the post's workers with a task open there. Untrained: these brains never sensed these tasks. Measured at x0.3, a hand-written worker vs these brains: countdowns done 0.95 vs 0.12, count-ups on target 0.73 vs 0.006, both tasks of a pair done 0.79 vs 0.003. Source: plan-occupations O5s3; card O5s-a" & goto :gyms)
if "%C%"=="14" (set "GYM=countup" & set "WATCH=click a worker: orange diamond = its countdown, press before the bar runs out; teal ring with a number = its count-up and the ticks to its target, press on that tick, earlier spoils it. Not measured on its own: case 13 is the measured world. Source: plan-occupations O5s2c; card O5s-a" & goto :gyms)
if "%C%"=="15" (set "GYM=filler" & set "WATCH=click a worker: green square = the filler, filled while a press would pay, then it waits a while; orange diamond = its countdown. Measured in case 13's world: idle shift ticks spent on the filler 0.22 for the hand-written worker vs 0.12 for these brains. Source: plan-occupations O5s2b and O5s3; card O5s-a" & goto :gyms)
if "%C%"=="16" (set "GYM=tl" & set "WATCH=click a worker: orange diamond = its countdown, at one of its two stations (they alternate). Does it walk to the diamond, or stay on the post's cell (station 0)? Measured: with random stations, showing the station all the time or never changes these brains' tasks done by -0.002 (0.135 vs 0.137), and the far station gets about 1 percent of its tasks done; in this world a hand-written walker does 0.60 of countdowns, these brains 0.163. Source: plan-memory-reaction MR3 The chime on task-trained brains; card G3-b" & goto :gyms)
if "%C%"=="17" (set "GYM=wander" & set "WATCH=click a worker: orange diamond = its countdown at one of its two stations, drawn at random and named by the chime; it stays open 20 ticks. Do workers head for the diamond, or walk about? Measured in the gym (adult founders, no births; this view breeds): the far station gets 0.063 of its tasks done (held-out median of the best 10; case 16's own brains in these rules 0.010, training), 0.006 with the task senses hidden; by their own moves (the scripted walk-in left out), steps that close on the open station minus steps that open from it, per step: -0.029 toward the far station and -0.045 toward the post's cell, against +0.002 and +0.024 for case 16's brains. Source: plan-memory-reaction MR3 Check (ii) and the easy gym; card G3-b" & goto :gyms)
if defined P goto :preset
echo  Not a choice: %C%
goto :end

:walls
set "WORLD=zero-food"
set "POOL=z3-best-2d"
rem x0.6: the hunger T1c was measured at (scripts/t1_walls.py's --scale default)
set "SCALEDEF=0.6"
if "%C%"=="6" (set "EXTRA=walls=border") else (set "EXTRA=walls=rooms")
goto :common

:loiter
rem The loiter world: LW6's --set in runs/relay-LW/commands.txt, minus what the sandbox world already
rem has (the zero-food rules, sandbox, sandbox_wage 0.4; plain wage 4 x 0.25 = the loop's 1.0), at x0.6,
rem the loop's last round.
set "WORLD=sandbox"
set "SCALEDEF=0.6"
set "EXTRA=sandbox_task_ticks=4,sandbox_effort=0.5,walk_to_shift=false,sandbox_margin=1,post_moves=true,post_far_pain=0.02,post_far_distance=8"
goto :common

:breeders
rem E1's own measure of mating was in the no-walls world at x0.6 (runs/relay-E1/proxy/effort-x06.json).
set "WORLD=zero-food"
set "POOL=e1-border-best-2d"
set "SCALEDEF=0.6"
set "EXTRA="
goto :common

:chime
rem G3's loop rules (runs/relay-G3/commands.txt) minus the sandbox world's own, at x0.6, its last round
rem (the loop's cue was 0 from round 3, so no cue here).
set "WORLD=sandbox"
set "POOL=g3-buffer-best-2d"
set "SCALEDEF=0.6"
set "EXTRA=%CHIMEBUF%,sandbox_effort=0.5"
goto :common

:gyms
rem The O5s task world (scripts/o5s_test.py WORLD_SET) is this sandbox world plus the four rules in case 13's
rem EXTRA (tests/test_view.py checks it against o5s_test.WORLD_SET); at x0.3 and with g2a-effort05-best-2d, as
rem measured. Cases 14 and 15 keep one of the two new kinds each (the count-up needs one task per worker).
set "WORLD=sandbox"
set "POOL=g2a-effort05-best-2d"
set "SCALEDEF=0.3"
set "GYMBASE=sandbox_effort=0.5,sandbox_per_npc=true"
if "%GYM%"=="three" set "EXTRA=%GYMBASE%,sandbox_filler=true,sandbox_countup=true"
if "%GYM%"=="countup" set "EXTRA=%GYMBASE%,sandbox_countup=true"
if "%GYM%"=="filler" set "EXTRA=%GYMBASE%,sandbox_filler=true"
rem Case 16: the TL world (scripts/tl_world.py, WORLD_SET then TL_SET) and item TL's gym-trained pool, as measured.
if "%GYM%"=="tl" (set "POOL=tl-gym-2d-s2x16b" & set "EXTRA=%GYMBASE%,sandbox_filler=true,sandbox_countup=true,sandbox_task_ticks=4,walk_to_shift=false,sandbox_margin=1,post_moves=true,post_far_pain=0.02,post_far_distance=8")
rem Case 17: the direction gym's easy world (scripts/task_gym.py DIRECTION_STAGES with check (ii)'s and G3D-3's --set:
rem runs/relay-G3/commands.txt "easy direction gym") and its saved pool; tests/test_view.py checks it against the gym's rules. The gym's founders
rem are all adults and never breed (task_gym GYM_ONLY); here they age in and breed, so the view differs there.
if "%GYM%"=="wander" (set "POOL=dg-easy-gym-2d" & set "EXTRA=sandbox_effort=0,sandbox_per_npc=true,sandbox_filler=true,sandbox_countup=true,sandbox_task_ticks=20,walk_to_shift=true,sandbox_margin=1,post_moves=false,post_far_pain=0,post_far_distance=8,sandbox_chime=true,sandbox_chime_delay=2,sandbox_chime_memory=12,sandbox_chime_cue=1")
goto :common

:zerofood
set "WORLD=zero-food"
set "EXTRA="
echo.
echo  Brains: pool folder under snapshots\ (2D zero-food pools: z3-best-2d, o2-loopZ-best-2d)
set "POOL=z3-best-2d"
set /p "POOL=  Pool [z3-best-2d]: "
goto :common

:common
if not exist "snapshots\%POOL%\state.json" (
    echo  No pool at snapshots\%POOL% ^(snapshots are local only: train or copy one first^).
    goto :end
)
echo.
set "ENTRY=0"
set /p "ENTRY=  Pool entry, which brain [0]: "
set "SCALE=%SCALEDEF%"
if defined SCALEDEF (set /p "SCALE=  Hunger scale [%SCALEDEF%, as measured]: ") else (set /p "SCALE=  Hunger scale [view.py's default]: ")
set "WAGEOPTS="
if not "%WORLD%"=="sandbox" goto :afterwage
set "FRACTION="
set /p "FRACTION=  Plain wage, share of the loop's [view.py's default]: "
set "SWAGE="
set /p "SWAGE=  Pay per task done [view.py's default]: "
if defined FRACTION set "WAGEOPTS=--fraction %FRACTION%"
if defined SWAGE set "WAGEOPTS=%WAGEOPTS% --sandbox-wage %SWAGE%"
:afterwage
set "FOUNDERS="
set /p "FOUNDERS=  Founders [view.py's default]: "
set "SEED=0"
set /p "SEED=  Seed [0]: "
set "SPEED="
set /p "SPEED=  Ticks per second at the start, e.g. 2 to watch closely [view.py's default]: "
set "MORE="
set /p "MORE=  Extra rules, e.g. outhouses=true [none]: "

set "RULES="
if defined EXTRA set "RULES=%EXTRA%"
if defined MORE (if defined RULES (set "RULES=%RULES%,%MORE%") else (set "RULES=%MORE%"))
set OPTS=--world %WORLD% --dims 2 --pool "snapshots/%POOL%" --entry %ENTRY% %WAGEOPTS% --seed %SEED%
if defined SCALE set OPTS=%OPTS% --scale %SCALE%
if defined FOUNDERS set "OPTS=%OPTS% --founders %FOUNDERS%"
if defined SPEED set "OPTS=%OPTS% --speed %SPEED%"
if defined RULES set OPTS=%OPTS% --add "%RULES%"
goto :run

:plain
echo.
set "SEED=0"
set /p "SEED=  Seed [0]: "
set "OPTS=--world plain --dims 2 --seed %SEED%"
goto :run

:load
echo.
set "LOAD="
set /p "LOAD=  Snapshot folder, e.g. snapshots\baseline: "
if not defined LOAD (echo  No folder given. & goto :end)
set OPTS=--load "%LOAD%"
goto :run

:run
echo.
echo  Running: %PY% scripts\view.py %OPTS%
if defined WATCH echo  Watch for: %WATCH%
echo  (in the window: SPACE pause, + / - or the wheel or the buttons for speed, click an NPC, ESC quit)
echo.
"%PY%" scripts\view.py %OPTS%

:end
echo.
pause
endlocal
