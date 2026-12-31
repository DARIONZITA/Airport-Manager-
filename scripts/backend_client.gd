class_name BackendClient
extends Node
## P1.6 - Pool de HTTPRequest para o backend FastAPI (rotas, CSP/regras, ML/mirror).
## Timeout 2.5s e fallback por sinal quando o servidor estiver desligado.

signal route_ready(result: Dictionary, context: Dictionary)
signal route_failed(reason: String, payload: Dictionary, context: Dictionary)
signal schedule_ready(result: Dictionary)
signal schedule_failed(reason: String, payload: Dictionary)
signal ml_ready(endpoint: String, result: Dictionary)
signal ml_failed(endpoint: String, reason: String, payload: Dictionary)
signal mirror_ready(result: Dictionary)
signal mirror_failed(reason: String, payload: Dictionary)

const DEFAULT_BASE_URL := "http://127.0.0.1:8000"
const REQUEST_TIMEOUT_SEC := 2.5

@export var base_url: String = DEFAULT_BASE_URL

var _route_http: HTTPRequest
var _schedule_http: HTTPRequest
var _ml_http: HTTPRequest
var _mirror_http: HTTPRequest

var _route_busy := false
var _schedule_busy := false
var _ml_busy := false
var _mirror_busy := false

var _pending_route: Dictionary = {}
var _pending_schedule: Dictionary = {}
var _pending_ml: Dictionary = {}
var _pending_mirror: Dictionary = {}


func _ready() -> void:
	_route_http = _make_http("RouteHTTPRequest", _on_route_completed)
	_schedule_http = _make_http("ScheduleHTTPRequest", _on_schedule_completed)
	_ml_http = _make_http("MLHTTPRequest", _on_ml_completed)
	_mirror_http = _make_http("MirrorHTTPRequest", _on_mirror_completed)


func _make_http(node_name: String, callback: Callable) -> HTTPRequest:
	var http := HTTPRequest.new()
	http.name = node_name
	http.timeout = REQUEST_TIMEOUT_SEC
	http.request_completed.connect(callback)
	add_child(http)
	return http


func is_server_reachable_hint() -> bool:
	# Heurística simples: se nunca houve sucesso/falha não sabemos; o caller usa fallback no erro.
	return true


func request_taxi_route(payload: Dictionary, context: Dictionary = {}) -> bool:
	if _route_busy:
		var queued: Dictionary = _pending_route.get("queued", {})
		var queued_context: Dictionary = queued.get("context", {})
		if str(queued_context.get("purpose", "")) == "assignment" and str(context.get("purpose", "")) == "preview":
			return true
		_pending_route["queued"] = {"payload": payload, "context": context}
		return true
	var started := _start_post(_route_http, "/api/taxi-route", payload, "_route", context)
	if started:
		_pending_route["context"] = context
	return started


func request_schedule(payload: Dictionary) -> bool:
	if _schedule_busy:
		_pending_schedule = {"queued": payload}
		return false
	return _start_post(_schedule_http, "/api/schedule", payload, "_schedule")


func request_ml(endpoint: String, payload: Dictionary) -> bool:
	# endpoint: "/api/predict-delay" | "/api/mirror/step" | "/api/adapt-difficulty" | ...
	if _ml_busy:
		# Só junta à fila: apagar o resto perdia a identificação do pedido em curso.
		_pending_ml["queued_endpoint"] = endpoint
		_pending_ml["queued"] = payload
		return false
	_pending_ml["endpoint"] = endpoint
	return _start_post(_ml_http, endpoint, payload, "_ml")

func request_mirror_step(payload: Dictionary) -> bool:
	if _mirror_busy:
		_pending_mirror["queued"] = payload
		return true
	return _start_post(_mirror_http, "/api/mirror/step", payload, "_mirror")


func request_ml_get(endpoint: String) -> bool:
	# endpoint: "/api/ml-metrics"
	if _ml_busy:
		return false
	var url := base_url.rstrip("/") + endpoint
	var err := _ml_http.request(url, [], HTTPClient.METHOD_GET)
	if err != OK:
		ml_failed.emit(endpoint, "HTTP GET não iniciou (err=%d)" % err, {})
		return false
	_ml_busy = true
	_pending_ml = {"endpoint": endpoint, "payload": {}}
	return true


func _start_post(http: HTTPRequest, path: String, payload: Dictionary, slot: String, context: Dictionary = {}) -> bool:
	var url := base_url.rstrip("/") + path
	var headers := ["Content-Type: application/json"]
	var body := JSON.stringify(payload)
	var err := http.request(url, headers, HTTPClient.METHOD_POST, body)
	if err != OK:
		_on_request_start_error(slot, "HTTP request não iniciou (err=%d)" % err, payload, path, context)
		return false
	_set_busy(slot, true)
	if slot == "_route":
		_pending_route = {"payload": payload}
	elif slot == "_schedule":
		_pending_schedule = {"payload": payload}
	elif slot == "_mirror":
		_pending_mirror = {"payload": payload}
	else:
		_pending_ml["payload"] = payload
		_pending_ml["endpoint"] = path
	return true


func _set_busy(slot: String, value: bool) -> void:
	match slot:
		"_route":
			_route_busy = value
		"_schedule":
			_schedule_busy = value
		"_mirror":
			_mirror_busy = value
		"_ml":
			_ml_busy = value


func _on_request_start_error(slot: String, reason: String, payload: Dictionary, endpoint: String = "", context: Dictionary = {}) -> void:
	match slot:
		"_route":
			route_failed.emit(reason, payload, context)
		"_schedule":
			schedule_failed.emit(reason, payload)
		"_mirror":
			mirror_failed.emit(reason, payload)
		"_ml":
			ml_failed.emit(endpoint, reason, payload)


func _parse_json_body(body: PackedByteArray) -> Variant:
	var text := body.get_string_from_utf8()
	if text == "":
		return {}
	return JSON.parse_string(text)


func _on_route_completed(result: int, response_code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	_route_busy = false
	var payload: Dictionary = _pending_route.get("payload", {})
	var context: Dictionary = _pending_route.get("context", {})
	var parsed: Variant = _parse_json_body(body)
	if result != HTTPRequest.RESULT_SUCCESS:
		route_failed.emit("Falha de rede/timeout (result=%d)" % result, payload, context)
	elif response_code < 200 or response_code >= 300:
		var detail := ""
		if parsed is Dictionary and parsed.has("detail"):
			detail = str(parsed["detail"])
		route_failed.emit("HTTP %d %s" % [response_code, detail], payload, context)
	elif parsed is Dictionary:
		route_ready.emit(parsed, context)
	else:
		route_failed.emit("Resposta JSON inválida", payload, context)
	_drain_queue("_route")


func _on_schedule_completed(result: int, response_code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	_schedule_busy = false
	var payload: Dictionary = _pending_schedule.get("payload", {})
	var parsed: Variant = _parse_json_body(body)
	if result != HTTPRequest.RESULT_SUCCESS:
		schedule_failed.emit("Falha de rede/timeout (result=%d)" % result, payload)
		_drain_queue("_schedule")
		return
	if response_code < 200 or response_code >= 300:
		var detail := ""
		if parsed is Dictionary and parsed.has("detail"):
			detail = str(parsed["detail"])
		schedule_failed.emit("HTTP %d %s" % [response_code, detail], payload)
		_drain_queue("_schedule")
		return
	if parsed is Dictionary:
		schedule_ready.emit(parsed)
	else:
		schedule_failed.emit("Resposta JSON inválida", payload)
	_drain_queue("_schedule")


func _on_ml_completed(result: int, response_code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	_ml_busy = false
	var endpoint := str(_pending_ml.get("endpoint", ""))
	var payload: Dictionary = _pending_ml.get("payload", {})
	var parsed: Variant = _parse_json_body(body)
	if result != HTTPRequest.RESULT_SUCCESS:
		ml_failed.emit(endpoint, "Falha de rede/timeout (result=%d)" % result, payload)
		_drain_queue("_ml")
		return
	if response_code < 200 or response_code >= 300:
		var detail := ""
		if parsed is Dictionary and parsed.has("detail"):
			detail = str(parsed["detail"])
		ml_failed.emit(endpoint, "HTTP %d %s" % [response_code, detail], payload)
		_drain_queue("_ml")
		return
	if parsed is Dictionary:
		ml_ready.emit(endpoint, parsed)
	else:
		ml_failed.emit(endpoint, "Resposta JSON inválida", payload)
	_drain_queue("_ml")

func _on_mirror_completed(result: int, response_code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	_mirror_busy = false
	var payload: Dictionary = _pending_mirror.get("payload", {})
	var parsed: Variant = _parse_json_body(body)
	if result != HTTPRequest.RESULT_SUCCESS:
		mirror_failed.emit("Falha de rede/timeout (result=%d)" % result, payload)
	elif response_code < 200 or response_code >= 300:
		var detail := ""
		if parsed is Dictionary and parsed.has("detail"):
			detail = str(parsed["detail"])
		mirror_failed.emit("HTTP %d %s" % [response_code, detail], payload)
	elif parsed is Dictionary:
		mirror_ready.emit(parsed)
	else:
		mirror_failed.emit("Resposta JSON inválida", payload)
	_drain_queue("_mirror")


func _drain_queue(slot: String) -> void:
	# Se chegou um pedido novo enquanto um estava em curso, envia só o último.
	match slot:
		"_route":
			var q: Variant = _pending_route.get("queued", null)
			_pending_route.erase("queued")
			if q is Dictionary and q.get("payload") is Dictionary and q.get("context") is Dictionary:
				request_taxi_route(q["payload"], q["context"])
		"_schedule":
			var q: Variant = _pending_schedule.get("queued", null)
			_pending_schedule.erase("queued")
			if q is Dictionary:
				request_schedule(q)
		"_ml":
			var q: Variant = _pending_ml.get("queued", null)
			var ep := str(_pending_ml.get("queued_endpoint", ""))
			_pending_ml.erase("queued")
			_pending_ml.erase("queued_endpoint")
			if q is Dictionary and ep != "":
				request_ml(ep, q)
		"_mirror":
			var q: Variant = _pending_mirror.get("queued", null)
			_pending_mirror.erase("queued")
			if q is Dictionary:
				request_mirror_step(q)
