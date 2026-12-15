@echo off
rem Used as OWLViz's "Path to DOT" in Protege (File > Preferences > OWLViz).
rem OWLViz 5.0.3 runs: DOT FILE -q -o FILE, i.e. it reads its graph from FILE and expects
rem the laid-out graph back in the same FILE. Graphviz 16.1.2 keeps FILE open while writing,
rem so Windows refuses ("Could not open ... for writing : Permission denied") and OWLViz
rem gets no layout. This script lets dot write to FILE.out and then moves it over FILE.
"%~dp0Graphviz-16.1.2-win64\bin\dot.exe" "%~1" -q -o "%~1.out"
if errorlevel 1 exit /b 1
move /y "%~1.out" "%~1" >nul
