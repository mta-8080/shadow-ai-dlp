.DEFAULT_GOAL := ayuda
.PHONY: ayuda env arrancar parar logs estado simular pruebas lint formato splunk-app limpiar

ayuda: ## Muestra esta ayuda
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  make %-12s %s\n", $$1, $$2}'

env: ## Crea .env a partir de la plantilla con una clave de seudonimización aleatoria
	@test -f .env && echo ".env ya existe, no se toca" || { \
		cp .env.example .env; \
		clave=$$(python3 -c "import secrets; print(secrets.token_hex(32))"); \
		sed -i.bak "s/^SEUDONIMO_CLAVE=.*/SEUDONIMO_CLAVE=$$clave/" .env && rm -f .env.bak; \
		echo ".env creado. Cambia PIHOLE_PASSWORD antes de arrancar."; }

arrancar: ## Construye y arranca el sensor
	docker compose up -d --build

parar: ## Para el sensor
	docker compose down

logs: ## Muestra los logs del clasificador y de la DLP
	docker compose logs -f clasificador dlp

estado: ## Estado y salud de los contenedores
	docker compose ps

simular: ## Lanza consultas DNS de prueba contra el sensor local
	./scripts/simular_uso.sh

pruebas: ## Ejecuta las pruebas automáticas
	python3 -m pytest

lint: ## Revisa el estilo del código
	ruff check .
	ruff format --check .

formato: ## Formatea el código
	ruff check --fix .
	ruff format .

splunk-app: ## Empaqueta la app de Splunk en dist/shadowai.tgz
	@mkdir -p dist
	tar -czf dist/shadowai.tgz -C splunk shadowai
	@echo "App lista: dist/shadowai.tgz (Apps > Manage Apps > Install app from file)"

limpiar: ## Borra los datos generados (logs, eventos y CA de mitmproxy)
	docker compose down
	rm -rf datos/ dist/
