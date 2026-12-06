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
if "%P%"=="4" (set "POOL=g2b-buffer-best-2d" & set "EXTRA=sandbox_chime=true,sandbox_chime_delay=2,sandbox_task_ticks=4,sandbox_chime_memory=12")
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
echo    6  border wall        z3-best-2d at hunger x0.6: collapses rise 8x
echo                         tests, no training: workers raised in an open wrap-around world meet an edge;
echo                         can they still get to work and stay fed without bumping it?
echo    7  rooms              z3-best-2d at hunger x0.6: collapses rise 11x
echo                         tests, no training: the same workers in two rooms joined by a one-cell door;
echo                         can they cross through the door? (try extra rules wall_door_width=5: the numbers are a 1-cell door's)
echo    8  lopsided food      (solved) plain world, seed 0: food type 2 has 0.61 of type 0's
echo                         a map check, no brains taught: is each food type's share fair?
echo  (solved) = decided, kept to compare against: its Watch line gives the decision.
set "C=1"
set /p "C=  Choose [1]: "
set "WORLD=sandbox"
set "P="
if "%C%"=="1" (set "P=1" & set "WATCH=magenta = pressed sandbox; the sim refuses a press off the task's station or with no task open. Measured: only 6-18 percent of presses are on a station. Source: plan-memory-reaction MR3, Check e")
if "%C%"=="2" (set "P=3" & set "WATCH=the chime names a station for one tick; its task opens 2 ticks later. Measured: no brain goes to the named station. Source: MR3, G2b")
if "%C%"=="3" (set "P=4" & set "WATCH=the chime is held in a 12-tick scripted buffer the brain reads. Measured: still no brain uses it. Source: MR3, G2b")
if "%C%"=="4" (set "P=5" & set "WATCH=every press costs hunger. Measured: jobs score 0.33, mean of rounds 1-5; about 1,100 refused presses per race world. Source: MR3, Smaller effort")
if "%C%"=="5" (set "P=6" & set "WATCH=effort 0.5. Measured: jobs score 0.45, mean of rounds 1-5; about 2,430 refused presses per race world. Source: MR3, Smaller effort")
if "%C%"=="6" (set "WATCH=red = collapsed. The border ends the wrap-around, but directions still point the wrap way. Measured: 8.0 vs 1.0 collapses per 1,000 NPC-ticks, partly the posts' walk script, which can't see walls. Source: plan-sidescroller rung 1, cards T1-a and E1-b" & goto :walls)
if "%C%"=="7" (set "WATCH=red = collapsed. Measured: 11.3 vs 1.0 collapses per 1,000 NPC-ticks, partly the posts' walk script, which can't see walls. Source: plan-sidescroller rung 1, cards T1-a and E1-b" & goto :walls)
if "%C%"=="8" (set "WATCH=blue, food type 2, holds 0.61 of type 0's food: its patches overlap. Type another seed to compare. Measured 2026-12-05 for seed 0; over 400 seeds the types even out; the cause: sim/world.py divides each type's patches by their own peak. Solved (5zorro, 2026-12-05): left as is, since every trainer races many seeds" & goto :plain)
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
