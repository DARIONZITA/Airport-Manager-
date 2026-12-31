extends Node
## Pessoa 2 — liga o jogo aos três motores Python:
##   /api/evaluate-rules  (regras lógicas R1-R6)
##   /api/schedule        (CSP com OR-Tools)
##   /api/mirror/step     (adversário espelhado)
## Se o servidor estiver desligado, o jogo continua com o comportamento local.

var jogo: Node                       # o main.gd
var base_url := "http://127.0.0.1:8000"

var _regras_http: HTTPRequest
var _plano_http: HTTPRequest
var _duelo_http: HTTPRequest
var _regras_ocupado := false
var _plano_ocupado := false
var _duelo_ocupado := false

var _nivel_id := 0                   # muda a cada nível: respostas antigas são ignoradas
var _pedido_nivel_plano := 0
var _pedido_nivel_duelo := 0
var _reiniciar_duelo := true
var _ultimo_tick := 0
var _pontos_rival_antes := 0
var _avisou_offline := false

var _regras: Dictionary = {}         # última resposta das regras
var _repetir_regras := false
var _voo_prova: Dictionary = {}
var _mostrar_prova := false


func _ready() -> void:
	_regras_http = _criar_http(_ao_receber_regras)
	_plano_http = _criar_http(_ao_receber_plano)
	_duelo_http = _criar_http(_ao_receber_duelo)


func _criar_http(resposta: Callable) -> HTTPRequest:
	var http := HTTPRequest.new()
	http.timeout = 10.0
	http.request_completed.connect(resposta)
	add_child(http)
	return http


func _enviar(http: HTTPRequest, caminho: String, dados: Dictionary) -> bool:
	var erro := http.request(base_url + caminho, ["Content-Type: application/json"],
			HTTPClient.METHOD_POST, JSON.stringify(dados))
	return erro == OK


## Devolve o JSON da resposta, ou um dicionário vazio se algo falhou.
func _ler(resultado: int, codigo: int, corpo: PackedByteArray) -> Dictionary:
	if resultado == HTTPRequest.RESULT_SUCCESS and codigo == 200:
		var dados: Variant = JSON.parse_string(corpo.get_string_from_utf8())
		if dados is Dictionary:
			_avisou_offline = false
			return dados
	if not _avisou_offline:
		_avisou_offline = true
		push_warning("P2: servidor de IA indisponível (resultado=%d, HTTP=%d)" % [resultado, codigo])
		jogo._show_toast("Servidor de IA desligado: a usar modo local.")
	return {}


func _voo_para_api(voo: Dictionary) -> Dictionary:
	return {"id": voo["id"], "class": voo["class"], "priority": voo["priority"],
			"fuel": maxf(0.0, float(voo["fuel"])), "state": voo["state"]}


func _voos_no_radar() -> Array:
	var lista: Array = []
	for voo in jogo.flights:
		if voo["state"] == "radar":
			lista.append(_voo_para_api(voo))
	return lista


# ------------------------------------------------------------------ níveis
func novo_nivel() -> void:
	_nivel_id += 1
	_reiniciar_duelo = true
	_pontos_rival_antes = jogo.ai_mirror_score
	_voo_prova = {}


# ------------------------------------------------------------------ regras
func avaliar_regras() -> void:
	if _regras_ocupado:
		_repetir_regras = true
		return
	var voos: Array = []
	if not _voo_prova.is_empty():
		voos.append(_voo_para_api(_voo_prova))
	_regras_ocupado = _enviar(_regras_http, "/api/evaluate-rules", {
		"weather_mode": jogo.weather_mode,
		"enforce_r1": jogo.logic_enforce_r1,
		"flights": voos,
	})


## Botão "Porquê esta decisão?": pede a cadeia de prova do voo em causa.
func porque(voo: Dictionary) -> void:
	_voo_prova = voo
	_mostrar_prova = true
	avaliar_regras()


func pista_interditada(pista: String) -> bool:
	if _regras.is_empty():   # sem servidor: regra local
		return jogo.logic_enforce_r1 and jogo.storm_active and pista == "27R"
	return ("RWY-" + pista) in _regras.get("blocked_runways", [])


func duracao_pista() -> float:
	if _regras.is_empty():
		return 7.5 if jogo.storm_active else 5.5
	return 7.5 if int(_regras.get("runway_separation", 2)) == 3 else 5.5


func _ao_receber_regras(resultado: int, codigo: int, _h: PackedStringArray, corpo: PackedByteArray) -> void:
	_regras_ocupado = false
	_regras = _ler(resultado, codigo, corpo)
	if _repetir_regras:
		_repetir_regras = false
		avaliar_regras()
		return
	if _mostrar_prova and jogo.f1_proof_label:
		_mostrar_prova = false
		var cadeia: String = str(_regras.get("explanation", "Servidor desligado: sem cadeia de prova."))
		jogo.f1_proof_label.text = "%s\n\nREGRAS (motor Python):\n%s" % [jogo.last_proof_text, cadeia]


# ------------------------------------------------------------------ CSP
## Pede ao CSP o que fazer AGORA (botões "Auto IA", "Reorganizar" e Modo Demo).
func pedir_plano() -> void:
	if _plano_ocupado:
		return
	var voos := _voos_no_radar()
	if voos.is_empty():
		return
	var pistas: Array = []
	for pista in jogo.runway_times:
		if not jogo.csp_enforce_separation or jogo.runway_times[pista] <= 0.0:
			pistas.append("RWY-" + pista)
	var portoes: Array = []
	for portao in jogo.gate_times:
		if not jogo.csp_enforce_separation or jogo.gate_times[portao] <= 0.0:
			portoes.append(portao)
	if pistas.is_empty() or portoes.is_empty():
		jogo.status_label.text = "CSP: a aguardar pista ou portão livre."
		return
	_pedido_nivel_plano = _nivel_id
	_plano_ocupado = _enviar(_plano_http, "/api/schedule", {
		"flights": voos,
		"available_runways": pistas,
		"available_gates": portoes,
		"weather_mode": jogo.weather_mode,
		"enforce_separation": jogo.csp_enforce_separation,
		"enforce_class": jogo.csp_enforce_class,
		"enforce_r1": jogo.logic_enforce_r1,
		"slot_duration_s": 1.0,          # slot 0 = pode avançar já
	})


func _ao_receber_plano(resultado: int, codigo: int, _h: PackedStringArray, corpo: PackedByteArray) -> void:
	_plano_ocupado = false
	var plano := _ler(resultado, codigo, corpo)
	if _pedido_nivel_plano != _nivel_id or jogo.level_ended:
		return
	if plano.is_empty():
		jogo._auto_assign_local()
		return
	for a in plano.get("assignments", []):
		if int(a["slot"]) != 0:
			continue
		var pista: String = str(a["pista"]).trim_prefix("RWY-")
		var portao: String = str(a["portao"])
		# O estado pode ter mudado enquanto o servidor calculava
		if jogo.csp_enforce_separation and (jogo.runway_times[pista] > 0.0 or jogo.gate_times[portao] > 0.0):
			return
		for voo in jogo.flights:
			if voo["id"] == a["voo"] and voo["state"] == "radar":
				jogo._try_assign_flight(voo, pista, portao)
				jogo.last_proof_text += "\n5. OR-Tools: %s em %.0f ms" % [plano["status"], float(plano["solve_ms"])]
				if jogo.f1_proof_label:
					jogo.f1_proof_label.text = jogo.last_proof_text
				return
	jogo.status_label.text = "CSP: nenhum voo pode avançar agora."


# ------------------------------------------------------------------ duelo
## Chamado a cada frame enquanto o nível corre. 1 tick = 1 segundo de jogo.
func atualizar_duelo() -> void:
	if _duelo_ocupado:
		return
	var tick := int(jogo.level_elapsed_min * 2.0)
	if not _reiniciar_duelo and tick <= _ultimo_tick:
		return
	var dados := {
		"seed": _nivel_id,
		"level": jogo.current_level,
		"tick": 0 if _reiniciar_duelo else tick,
		"weather_mode": jogo.weather_mode,
		"demo_mode": jogo.demo_mode,
	}
	if _reiniciar_duelo:
		dados["new_flights"] = _voos_no_radar()   # o rival recebe os mesmos voos
	_ultimo_tick = int(dados["tick"])
	_pedido_nivel_duelo = _nivel_id
	_duelo_ocupado = _enviar(_duelo_http, "/api/mirror/step", dados)


func _ao_receber_duelo(resultado: int, codigo: int, _h: PackedStringArray, corpo: PackedByteArray) -> void:
	_duelo_ocupado = false
	var r := _ler(resultado, codigo, corpo)
	if r.is_empty() or _pedido_nivel_duelo != _nivel_id:
		return
	_reiniciar_duelo = false
	jogo.ai_mirror_score = _pontos_rival_antes + int(r["ai_score"])
	var nome := "Agente B" if jogo.demo_mode else "IA Rival"
	jogo.ai_score_label.text = "%s: %d" % [nome, jogo.ai_mirror_score]
