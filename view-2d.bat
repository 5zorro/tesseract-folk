@echo off
rem Launcher for the 2D viewer (scripts/view.py): asks for each setting, Enter keeps the
rem default shown in [brackets], then opens the window. Double-click it, or run it from cmd.
rem An empty answer leaves the option out, so view.py's own default applies (python scripts\view.py
rem --help); only the pool, entry and seed have the launcher's own defaults.
setlocal EnableExtensions
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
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
set "W=1"
set /p "W=  Choose [1]: "
if "%W%"=="2" goto :zerofood
if "%W%"=="3" goto :plain
if "%W%"=="4" goto :load
if not "%W%"=="1" (echo  Not a choice: %W% & goto :end)

:sandbox
set "WORLD=sandbox"
echo.
echo  Brains (every founder runs one entry of this pool):
echo    1  g2a-best-2d          random-seed brains that learned to do jobs, task visible (G2a)
echo    2  z3-best-2d           warm zero-food workers (Z3's hall)
echo    3  g2b-learned-best-2d  chime world, learned memory (G2b arm 1)
echo    4  g2b-buffer-best-2d   chime world, scripted chime buffer (G2b arm 2)
echo    5  g2a-effort-best-2d   job-doers trained with press effort (card G2-a option a)
echo    6  other                type a pool folder under snapshots\
set "P=1"
set /p "P=  Choose [1]: "
rem Each preset adds the rules its pool was trained in (view.py --add, on top of the world's own):
rem docs/plan-memory-reaction.md MR3 "G2b" and "Option a: effort". Pools don't record their rules yet.
set "EXTRA="
set "POOL="
if "%P%"=="1" set "POOL=g2a-best-2d"
if "%P%"=="2" set "POOL=z3-best-2d"
if "%P%"=="3" (set "POOL=g2b-learned-best-2d" & set "EXTRA=sandbox_chime=true,sandbox_chime_delay=2,sandbox_task_ticks=4")
if "%P%"=="4" (set "POOL=g2b-buffer-best-2d" & set "EXTRA=sandbox_chime=true,sandbox_chime_delay=2,sandbox_task_ticks=4,sandbox_chime_memory=12")
if "%P%"=="5" (set "POOL=g2a-effort-best-2d" & set "EXTRA=sandbox_effort=1.0")
if "%P%"=="6" set /p "POOL=  Pool folder name: "
if "%P%"=="6" if not defined POOL (echo  No pool folder given. & goto :end)
if not defined POOL (echo  Not a choice: %P% & goto :end)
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
set "SCALE="
set /p "SCALE=  Hunger scale [view.py's default]: "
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
set /p "SPEED=  Ticks per second at the start, e.g. 2 to watch closely [30]: "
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
echo  (in the window: SPACE pause, + / - or the wheel or the buttons for speed, click an NPC, ESC quit)
echo.
"%PY%" scripts\view.py %OPTS%

:end
echo.
pause
endlocal
