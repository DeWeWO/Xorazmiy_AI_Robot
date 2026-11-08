@echo off
chcp 65001 > nul
title XORAZMIY AI ROBOT - Boshqaruv Markazi
cls

echo ======================================================================
echo 🤖 XORAZMIY AI ROBOT - WINDOWS ISHGA TUSHIRUVCHI
echo Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab (Urganch)
echo ======================================================================
echo.

:: 1. .env faylini tekshirish
if not exist .env (
    echo [OGOHLANTIRISH] .env fayli topilmadi. .env.example dan nusxalanmoqda...
    copy .env.example .env > nul
    echo [ESLATMA] .env fayliga GROQ_API_KEY kalitingizni kiriting!
    echo.
)

:: 2. Python muhitini aniqlash
if exist .venv\Scripts\python.exe (
    set PYTHON_EXE=.venv\Scripts\python.exe
) else (
    set PYTHON_EXE=python
)

:: 3. Ko'krak ekrani brauzerini fonda ochish
start http://localhost:8080

:: 4. Asosiy dasturni ishga tushirish
%PYTHON_EXE% main.py

pause

