@echo off
echo ===================================================
echo   DEMARRAGE DU MONITORING MEDICAL (DOCKER FULL)
echo ===================================================

echo.
echo [1/3] Lancement de l'infrastructure complète...
echo (Inclus : API, BDD, Simulateur et Interface React)
:: Le --build garantit que si tu as changé le package.json, Docker se met à jour
docker compose up -d --build

echo.
echo [2/3] Verification de l'IA Mistral...
echo (Telechargement automatique si necessaire)
docker exec ollama_server ollama pull mistral

echo.
echo [3/3] Finalisation...
echo.
echo ===================================================
echo   DASHBOARD : http://localhost:5173
echo   API       : http://localhost:8000/api/profiles
echo ===================================================
echo.
echo Appuie sur une touche pour ouvrir le dashboard...
pause
start http://localhost:5173