class_name RouteRequestBuilder
extends RefCounted
## Constrói payloads para POST /api/taxi-route (P1.7) a partir do estado do jogo.

const RUNWAY_TO_NODE := {
	"09L": "R09_E",
	"27R": "R27_E",
}

const GATE_TO_NODE := {
	"G1": "G1",
	"G2": "G2",
	"G3": "G3",
	"G4": "G4",
	"G5": "G5",
	"G6": "G6",
}


static func runway_node(runway: String) -> String:
	return RUNWAY_TO_NODE.get(runway, "R09_E")


static func departure_node(runway: String) -> String:
	# As descolagens comecam na cabeceira Oeste.
	return "R27_W" if runway == "27R" else "R09_W"


static func gate_node(gate: String) -> String:
	return GATE_TO_NODE.get(gate, "G1")


static func build_taxi_route_payload(
	origin: String,
	destination: String,
	algorithm: String,
	weight: float,
	weather_mode: int,
	blocked_twy_segment: String,
	flights: Array = []
) -> Dictionary:
	var payload := {
		"origin": origin,
		"destination": destination,
		"algorithm": algorithm,
		"weight": weight,
		"weather": weather_mode,
		"blocked_segments": [],
		"traffic": build_traffic(flights),
	}
	if blocked_twy_segment != "":
		payload["blocked_segments"] = [blocked_twy_segment]
	return payload


static func build_preview_payload(
	selected_flight: Dictionary,
	runway: String,
	gate: String,
	algorithm: String,
	weight: float,
	weather_mode: int,
	blocked_twy_segment: String,
	flights: Array = []
) -> Dictionary:
	# Preview da chegada: pista -> portão (fluxo atual do _compute_taxi_waypoints).
	var origin := runway_node(runway)
	var destination := gate_node(gate)
	if not selected_flight.is_empty():
		# Mantemos pista/portão escolhidos no painel; o voo só contextualiza o pedido.
		pass
	return build_taxi_route_payload(origin, destination, algorithm, weight, weather_mode, blocked_twy_segment, flights)


static func build_traffic(flights: Array) -> Dictionary:
	# Heurística simples (P1.6/P1.7): marca congestão (+50, regra R5) nos segmentos
	# da TWY_A ocupados por aviões em taxi_in/taxi_out.
	# Sem posição de nó exata no estado atual, usamos o portão destino/origem do voo.
	var traffic := {}
	var counts := {}
	for f in flights:
		if not (f is Dictionary):
			continue
		var state := str(f.get("state", ""))
		if state != "taxi_in" and state != "taxi_out":
			continue
		var gate_idx := int(f.get("gate_idx", -1))
		for edge in _edges_for_gate_idx(gate_idx):
			counts[edge] = int(counts.get(edge, 0)) + 1
	for edge in counts.keys():
		if int(counts[edge]) >= 1:
			traffic[edge] = 50.0
	return traffic


static func _edges_for_gate_idx(gate_idx: int) -> Array[String]:
	# Aproximação por zona do portão na TWY_A (suficiente para penalizar o corredor certo).
	match gate_idx:
		0:
			return ["A_W-A_G1", "A_G1-A_C1"]
		1:
			return ["A_C1-A_G2", "A_G2-A_G3"]
		2:
			return ["A_G2-A_G3", "A_G3-A_G4"]
		3:
			return ["A_G3-A_G4", "A_G4-A_C2"]
		4:
			return ["A_C2-A_G5", "A_G5-A_G6"]
		5:
			return ["A_G5-A_G6", "A_G6-A_E"]
		_:
			return []


static func parse_coordinates(raw_coords: Variant) -> Array[Vector3]:
	var pts: Array[Vector3] = []
	if not (raw_coords is Array):
		return pts
	for item in raw_coords:
		if item is Array and item.size() >= 2:
			var x := float(item[0])
			var z := float(item[1])
			pts.append(Vector3(x, 0.14, z))
	return pts
