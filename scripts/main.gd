extends Node3D

# --- Game State ---
var flights: Array = []
var selected_index: int = -1
var current_level: int = 1
var score: int = 0
var safety: int = 100
var simulated_minutes: float = 480.0
var sim_speed: float = 1.0
var weather_mode: int = 0 # 0: Sol, 1: Entardecer, 2: Noite, 3: Tempestade
var storm_active: bool = false
var level_ended: bool = false
var game_started: bool = false
var demo_mode: bool = false
var is_paused: bool = false
var demo_timer: float = 0.0
var ai_mirror_score: int = 0
var ai_mirror_agent_a_score: int = 0
var ai_mirror_agent_b_score: int = 0
var ai_mirror_timer: float = 0.0
var ai_mirror_elapsed_s: float = 0.0
var ai_mirror_seed: int = 0
var ai_mirror_seed_sent: bool = false
var ai_mirror_error_shown: bool = false
var toast_timer: float = 0.0

var on_time_count: int = 0
var delayed_count: int = 0
var diverted_count: int = 0
var conflicts_count: int = 0
var fuel_ui_timer: float = 0.0
var level_elapsed_min: float = 0.0
var last_flight_delay_min: float = 0.0
var total_delay_min: float = 0.0
var adapted_params: Dictionary = {}
var level_start_score: int = 0
var ml_metrics_loaded: bool = false

# Segundos entre chegadas (a 1x), afinados com backend_ai/training/evaluate_agents.py:
# difíceis, mas possíveis de ganhar.
const INTERVALO_CHEGADAS_S: Dictionary = {1: 8.0, 2: 3.0, 3: 6.0, 4: 4.0}
const INTERVALO_MIN_TEMPESTADE_S: float = 7.0  # nível 4 adaptado, com uma só pista

var runway_times: Dictionary = {"09L": 0.0, "27R": 0.0}
var gate_times: Dictionary = {"G1": 0.0, "G2": 0.0, "G3": 0.0, "G4": 0.0, "G5": 0.0, "G6": 0.0}

# --- 3D References ---
var world_env: WorldEnvironment
var sky_mat: ProceduralSkyMaterial
var sun_light: DirectionalLight3D
var tower_radar: Node3D
var route_container: Node3D
var obstacle_container: Node3D
var blocked_twy_segment: String = ""
var rain_particles: GPUParticles3D
var clouds: Array[Node3D] = []
var runway_lights: Array[StandardMaterial3D] = []
var taxi_lights: Array[StandardMaterial3D] = []
var terminal_amber_lights: Array[StandardMaterial3D] = []
var state_icons: Dictionary = {}
var aircraft_nodes: Dictionary = {}
var vehicle_agents: Array = []
var gate_markers: Dictionary = {}

# --- Audio ---
var sfx_click: AudioStreamPlayer
var sfx_confirm: AudioStreamPlayer
var sfx_error: AudioStreamPlayer
var sfx_bong: AudioStreamPlayer

# --- Camera State ---
var camera: Camera3D
var cam_target: Vector3 = Vector3(0, 0, 8)
var cam_yaw: float = 38.0
var cam_pitch: float = -38.0
var cam_distance: float = 135.0
var is_orbiting: bool = false

# --- UI References ---
var flight_list: ItemList
var runway_option: OptionButton
var gate_option: OptionButton
var level_label: Label
var score_label: Label
var ai_score_label: Label
var safety_label: Label
var time_label: Label
var pause_button: Button
var speed_button: Button
var weather_button: Button
var mode_button: Button
var status_label: Label
var card_title: Label
var card_compat: Label
var card_fuel_bar: ProgressBar
var toast_panel: PanelContainer
var toast_label: Label
var menu_panel: PanelContainer
var left_panel_ref: PanelContainer
var left_body_col: VBoxContainer
var radar_toggle_btn: Button
var radar_collapsed: bool = false
var bottom_bar_ref: PanelContainer
var tutorial_panel: PanelContainer
var tutorial_title: Label
var tutorial_body: Label
var tutorial_next_btn: Button
var tutorial_active: bool = false
var tutorial_step: int = 0
var tutorial_completed: bool = false
const SETTINGS_PATH: String = "user://settings.cfg"
var search_algo: String = "A*"
var search_weight: float = 1.0
var csp_enforce_separation: bool = true
var csp_enforce_class: bool = true
var logic_enforce_r1: bool = true
var last_proof_text: String = "Nenhuma decisão tomada ainda."
var f1_algo_option: OptionButton
var f1_weight_label: Label
var f1_search_stats: Label
var f1_agent_state: Label
var f1_proof_label: Label
var f1_ml_label: Label
var route_hud_label: Label
var _last_assigned_flight_id: String = ""
var _route_visual_nodes: Dictionary = {}
var _route_visual_signatures: Dictionary = {}
var _route_visual_states: Dictionary = {}
var tower_info_labels: Array[Label] = []
var defense_panel: PanelContainer
var result_panel: PanelContainer
var result_title: Label
var result_body: Label
var result_btn: Button
var font_regular: Font
var font_bold: Font

# --- Backend HTTP (P1.6 / P1.7) ---
var backend_client: Node
var _last_route_result: Dictionary = {}
var _route_preview_active: bool = false
var _pending_route_ctx: Dictionary = {}

const BackendClientScript := preload("res://scripts/backend_client.gd")
const RouteRequestBuilderScript := preload("res://scripts/route_request_builder.gd")

const GATE_X: Array[float] = [-30.0, -18.0, -6.0, 6.0, 18.0, 30.0]
const GATE_Z: float = -6.5
const TWY_Z: float = 6.5
const TWY_B_Z: float = 16.0
const RUNWAY_Z: Dictionary = {"09L": 28.0, "27R": 52.0}

func _ready() -> void:
	_load_fonts()
	_load_settings()
	_setup_audio()
	_create_world()
	_create_ui()
	_setup_backend_client()
	_start_level(1)

func _load_settings() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(SETTINGS_PATH) == OK:
		tutorial_completed = bool(cfg.get_value("tutorial", "completed", false))

func _save_tutorial_completed() -> void:
	tutorial_completed = true
	var cfg := ConfigFile.new()
	cfg.load(SETTINGS_PATH)
	cfg.set_value("tutorial", "completed", true)
	cfg.save(SETTINGS_PATH)

func _setup_backend_client() -> void:
	backend_client = BackendClientScript.new()
	backend_client.name = "BackendClient"
	add_child(backend_client)
	backend_client.route_ready.connect(_on_backend_route_ready)
	backend_client.route_failed.connect(_on_backend_route_failed)
	backend_client.ml_ready.connect(_on_backend_ml_ready)
	backend_client.ml_failed.connect(_on_backend_ml_failed)
	backend_client.mirror_ready.connect(_on_backend_mirror_ready)
	backend_client.mirror_failed.connect(_on_backend_mirror_failed)
	backend_client.request_ml_get("/api/ml-metrics")

func _load_fonts() -> void:
	if ResourceLoader.exists("res://assets/fonts/Barlow/Barlow-Regular.ttf"):
		font_regular = load("res://assets/fonts/Barlow/Barlow-Regular.ttf")
	if ResourceLoader.exists("res://assets/fonts/Barlow/Barlow-Bold.ttf"):
		font_bold = load("res://assets/fonts/Barlow/Barlow-Bold.ttf")

func _setup_audio() -> void:
	sfx_click = _make_sfx("res://assets/audio/ui/click_001.ogg", -6.0)
	sfx_confirm = _make_sfx("res://assets/audio/ui/confirmation_001.ogg", -4.0)
	sfx_error = _make_sfx("res://assets/audio/ui/error_001.ogg", -4.0)
	sfx_bong = _make_sfx("res://assets/audio/ui/bong_001.ogg", -5.0)

func _make_sfx(path: String, volume_db: float) -> AudioStreamPlayer:
	var p := AudioStreamPlayer.new()
	if ResourceLoader.exists(path):
		p.stream = load(path)
	p.volume_db = volume_db
	add_child(p)
	return p

func _play_sfx(player: AudioStreamPlayer) -> void:
	if player and player.stream:
		player.play()

func _process(delta: float) -> void:
	_update_camera_pan(delta)
	_update_clouds(delta)

	if toast_timer > 0.0:
		toast_timer -= delta
		if toast_timer <= 0.0 and toast_panel:
			toast_panel.visible = false

	if not game_started or level_ended or is_paused:
		return

	var dt := delta * sim_speed
	simulated_minutes += dt * 0.5
	level_elapsed_min += dt * 0.5
	var total_mins := int(simulated_minutes) % 1440
	var hrs := total_mins / 60
	var mins := total_mins % 60
	time_label.text = "%02d:%02d  |  %.0fx" % [hrs, mins, sim_speed]

	for runway in runway_times:
		runway_times[runway] = maxf(0.0, runway_times[runway] - dt)
	for gate in gate_times:
		gate_times[gate] = maxf(0.0, gate_times[gate] - dt)

	if tower_radar:
		tower_radar.rotate_y(dt * 1.4)

	if demo_mode:
		demo_timer += dt
		if demo_timer >= 1.8:
			demo_timer = 0.0
			_auto_assign_next_flight()

	ai_mirror_timer += dt
	ai_mirror_elapsed_s += dt
	if ai_mirror_timer >= 1.8:
		ai_mirror_timer = fmod(ai_mirror_timer, 1.8)
		_request_mirror_step()

	_process_arrivals()
	_update_visual_flights(dt)
	_update_vehicles(dt)
	_update_gate_markers()
	_update_tower_live_info()
	_check_level_end()

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == KEY_F1:
			_toggle_defense_panel()
		elif event.keycode == KEY_TAB and game_started:
			_toggle_radar_panel()
		elif event.keycode == KEY_SPACE and game_started and not level_ended:
			_toggle_pause()
		elif (event.keycode == KEY_ENTER or event.keycode == KEY_KP_ENTER) and game_started and not level_ended:
			_assign_selected_flight()
	if event is InputEventMouseButton:
		if event.button_index == MOUSE_BUTTON_RIGHT:
			is_orbiting = event.pressed
		elif event.button_index == MOUSE_BUTTON_LEFT and event.pressed and game_started and not level_ended:
			_handle_3d_click(event.position)
		elif event.button_index == MOUSE_BUTTON_WHEEL_UP and event.pressed:
			cam_distance = clampf(cam_distance - 10.0, 45.0, 220.0)
			_update_camera_transform()
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN and event.pressed:
			cam_distance = clampf(cam_distance + 10.0, 45.0, 220.0)
			_update_camera_transform()
	elif event is InputEventMouseMotion and is_orbiting:
		cam_yaw -= event.relative.x * 0.35
		cam_pitch = clampf(cam_pitch - event.relative.y * 0.3, -78.0, -16.0)
		_update_camera_transform()

func _handle_3d_click(screen_pos: Vector2) -> void:
	if not camera:
		return
	var from := camera.project_ray_origin(screen_pos)
	var dir := camera.project_ray_normal(screen_pos)
	var query := PhysicsRayQueryParameters3D.create(from, from + dir * 450.0)
	var hit := get_world_3d().direct_space_state.intersect_ray(query)
	if hit.is_empty():
		return
	var collider: Object = hit["collider"]
	if collider is Node:
		var node := collider as Node
		if node.has_meta("flight_id"):
			var fid: String = str(node.get_meta("flight_id"))
			for i in range(flights.size()):
				if flights[i]["id"] == fid:
					flight_list.select(i)
					_on_flight_selected(i)
					return
		elif node.has_meta("gate_idx"):
			var g_idx: int = int(node.get_meta("gate_idx"))
			gate_option.selected = g_idx
			_play_sfx(sfx_click)
			status_label.text = "Portão G%d selecionado no mapa." % (g_idx + 1)
			if tutorial_active and tutorial_step == 2:
				_set_tutorial_step(3)

func _update_camera_pan(delta: float) -> void:
	var input_dir := Vector2.ZERO
	if Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP):
		input_dir.y -= 1.0
	if Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN):
		input_dir.y += 1.0
	if Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT):
		input_dir.x -= 1.0
	if Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT):
		input_dir.x += 1.0
	if input_dir != Vector2.ZERO:
		input_dir = input_dir.normalized()
		var yaw_rad := deg_to_rad(cam_yaw)
		var forward := Vector3(-sin(yaw_rad), 0, -cos(yaw_rad))
		var right := Vector3(cos(yaw_rad), 0, -sin(yaw_rad))
		cam_target += (right * input_dir.x - forward * input_dir.y) * delta * 65.0
		cam_target.x = clampf(cam_target.x, -90.0, 90.0)
		cam_target.z = clampf(cam_target.z, -55.0, 75.0)
		_update_camera_transform()

# ==============================================================================
# 3D WORLD & AIRPORT DIORAMA
# ==============================================================================

func _create_world() -> void:
	sky_mat = ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.22, 0.49, 0.78)
	sky_mat.sky_horizon_color = Color(0.65, 0.80, 0.90)
	sky_mat.ground_bottom_color = Color(0.18, 0.28, 0.22)
	sky_mat.ground_horizon_color = Color(0.45, 0.58, 0.52)

	var sky := Sky.new()
	sky.sky_material = sky_mat

	var environment := Environment.new()
	environment.background_mode = Environment.BG_SKY
	environment.sky = sky
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	environment.ambient_light_energy = 0.52
	environment.tonemap_mode = Environment.TONE_MAPPER_ACES
	environment.ssao_enabled = true
	environment.glow_enabled = true
	environment.glow_intensity = 0.18
	environment.glow_bloom = 0.03
	environment.glow_hdr_threshold = 1.05

	world_env = WorldEnvironment.new()
	world_env.environment = environment
	add_child(world_env)

	sun_light = DirectionalLight3D.new()
	sun_light.rotation_degrees = Vector3(-44, -36, 0)
	sun_light.light_energy = 0.92
	sun_light.shadow_enabled = true
	sun_light.directional_shadow_max_distance = 260.0
	sun_light.shadow_blur = 1.5
	add_child(sun_light)

	var ground := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(460, 360)
	ground.mesh = plane
	ground.position = Vector3(0, -0.04, 10)
	ground.material_override = _material(Color(0.25, 0.42, 0.29), false, 0.92)
	add_child(ground)

	_create_road_grid()
	_create_apron_and_taxiways()
	_add_runway(Vector3(-5, 0.04, RUNWAY_Z["09L"]), Vector3(176, 0.08, 16), "RWY 09L", true)
	_add_runway(Vector3(-5, 0.04, RUNWAY_Z["27R"]), Vector3(148, 0.08, 12), "RWY 27R", false)

	_create_terminal_and_tower()
	_create_gates()
	_create_jet_bridges()
	_create_trees()
	_create_horizon_hills()
	_create_clouds()
	_create_passengers()
	_create_parked_vehicles()
	_create_parking_lots()
	_create_rain_particles()

	route_container = Node3D.new()
	route_container.name = "RouteLines"
	add_child(route_container)

	obstacle_container = Node3D.new()
	obstacle_container.name = "TaxiwayObstacles"
	add_child(obstacle_container)

	_create_camera()

func _add_runway(pos: Vector3, size: Vector3, label_text: String, is_main: bool) -> void:
	var runway := MeshInstance3D.new()
	var box := BoxMesh.new()
	box.size = size
	runway.mesh = box
	runway.position = pos
	runway.material_override = _material(Color(0.13, 0.14, 0.16), false, 0.85)
	add_child(runway)

	var half_len := size.x * 0.44
	var x_pos := -half_len + 16.0
	while x_pos <= half_len - 16.0:
		var stripe := MeshInstance3D.new()
		var sbox := BoxMesh.new()
		sbox.size = Vector3(6.5, 0.02, 0.35)
		stripe.mesh = sbox
		stripe.position = Vector3(pos.x + x_pos, pos.y + 0.05, pos.z)
		stripe.material_override = _material(Color(0.95, 0.95, 0.90))
		add_child(stripe)
		x_pos += 13.0

	for end_sign in [-1.0, 1.0]:
		var tx: float = pos.x + float(end_sign) * (size.x * 0.5 - 6.0)
		var bar_count := 5 if is_main else 4
		for b in range(bar_count):
			var z_off := (b - (bar_count - 1) * 0.5) * 2.1
			var key := MeshInstance3D.new()
			var kbox := BoxMesh.new()
			kbox.size = Vector3(6.5, 0.02, 0.85)
			key.mesh = kbox
			key.position = Vector3(tx, pos.y + 0.05, pos.z + z_off)
			key.material_override = _material(Color(0.95, 0.95, 0.90))
			add_child(key)

	for z_side in [-size.z * 0.44, size.z * 0.44]:
		var edge := MeshInstance3D.new()
		var ebox := BoxMesh.new()
		ebox.size = Vector3(size.x - 4.0, 0.02, 0.28)
		edge.mesh = ebox
		edge.position = Vector3(pos.x, pos.y + 0.05, pos.z + z_side)
		edge.material_override = _material(Color(0.88, 0.88, 0.80))
		add_child(edge)

	var light_mat := _material(Color(1.0, 0.88, 0.58), true, 0.2, 1.4)
	runway_lights.append(light_mat)
	var lx := -size.x * 0.48
	while lx <= size.x * 0.48:
		for z_side in [-size.z * 0.5 - 0.5, size.z * 0.5 + 0.5]:
			var bulb := MeshInstance3D.new()
			var s := SphereMesh.new()
			s.radius = 0.25
			s.height = 0.5
			bulb.mesh = s
			bulb.position = Vector3(pos.x + lx, 0.22, pos.z + z_side)
			bulb.material_override = light_mat
			add_child(bulb)
		lx += 16.0

	var green_mat := _material(Color(0.2, 1.0, 0.45), true, 0.2, 1.8)
	var red_mat := _material(Color(1.0, 0.22, 0.22), true, 0.2, 1.8)
	runway_lights.append(green_mat)
	runway_lights.append(red_mat)
	for i in range(-2, 3):
		var gl := MeshInstance3D.new()
		var gs := SphereMesh.new()
		gs.radius = 0.24
		gl.mesh = gs
		gl.position = Vector3(pos.x - size.x * 0.5, 0.22, pos.z + i * 2.2)
		gl.material_override = green_mat
		add_child(gl)

		var rl := MeshInstance3D.new()
		rl.mesh = gs
		rl.position = Vector3(pos.x + size.x * 0.5, 0.22, pos.z + i * 2.2)
		rl.material_override = red_mat
		add_child(rl)

	var windsock := _instance_model("res://assets/models/windsock.glb")
	if windsock:
		windsock.position = Vector3(pos.x - size.x * 0.46, 0.0, pos.z - size.z * 0.5 - 3.0)
		windsock.scale = Vector3(0.85, 0.85, 0.85)
		add_child(windsock)

	var label_3d := Label3D.new()
	label_3d.text = label_text
	label_3d.position = pos + Vector3(-size.x * 0.45, 1.6, size.z * 0.65)
	label_3d.font_size = 42
	label_3d.outline_size = 8
	label_3d.modulate = Color(0.95, 0.98, 1.0)
	label_3d.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	add_child(label_3d)

func _create_apron_and_taxiways() -> void:
	var apron := MeshInstance3D.new()
	var abox := BoxMesh.new()
	abox.size = Vector3(110, 0.06, 22)
	apron.mesh = abox
	apron.position = Vector3(0, 0.02, -7)
	apron.material_override = _material(Color(0.36, 0.39, 0.41), false, 0.88)
	add_child(apron)

	# Parallel taxiways: TWY_A (z=6.5) and TWY_B (z=16.0)
	for tz in [TWY_Z, TWY_B_Z]:
		var twy := MeshInstance3D.new()
		var tbox := BoxMesh.new()
		tbox.size = Vector3(145, 0.06, 6.2)
		twy.mesh = tbox
		twy.position = Vector3(-11, 0.03, tz)
		twy.material_override = _material(Color(0.20, 0.22, 0.24), false, 0.85)
		add_child(twy)

	# Cross taxiways: West (-68), Center-West (-24), Center-East (12), East (45)
	for cx in [-68.0, -24.0, 12.0, 45.0]:
		var full_len := 46.0 if cx != -24.0 else 22.0
		var center_z := 29.0 if cx != -24.0 else 17.0
		var cross := MeshInstance3D.new()
		var cbox := BoxMesh.new()
		cbox.size = Vector3(6.2, 0.055, full_len)
		cross.mesh = cbox
		cross.position = Vector3(cx, 0.03, center_z)
		cross.material_override = _material(Color(0.20, 0.22, 0.24), false, 0.85)
		add_child(cross)

	var yellow_mat := _material(Color(0.94, 0.78, 0.22))
	var blue_mat := _material(Color(0.22, 0.68, 1.0), true, 0.2, 1.5)
	taxi_lights.append(blue_mat)
	for tz in [TWY_Z, TWY_B_Z]:
		for i in range(18):
			var dash := MeshInstance3D.new()
			var dbox := BoxMesh.new()
			dbox.size = Vector3(4.0, 0.02, 0.22)
			dash.mesh = dbox
			dash.position = Vector3(-76 + i * 7.5, 0.07, tz)
			dash.material_override = yellow_mat
			add_child(dash)

		for i in range(14):
			var lx := -74.0 + i * 10.5
			for z_off in [-3.2, 3.2]:
				var tl := MeshInstance3D.new()
				var ts := SphereMesh.new()
				ts.radius = 0.16
				tl.mesh = ts
				tl.position = Vector3(lx, 0.18, tz + z_off)
				tl.material_override = blue_mat
				add_child(tl)

func _create_road_grid() -> void:
	var road_mat := _material(Color(0.16, 0.17, 0.19), false, 0.9)
	for z in [-48.0, 70.0]:
		var road := MeshInstance3D.new()
		var rbox := BoxMesh.new()
		rbox.size = Vector3(210, 0.05, 6.0)
		road.mesh = rbox
		road.position = Vector3(0, 0.01, z)
		road.material_override = road_mat
		add_child(road)

	for x in [-96.0, 96.0]:
		var road := MeshInstance3D.new()
		var rbox := BoxMesh.new()
		rbox.size = Vector3(6.0, 0.05, 122)
		road.mesh = rbox
		road.position = Vector3(x, 0.01, 11)
		road.material_override = road_mat
		add_child(road)

func _create_terminal_and_tower() -> void:
	var terminal := _instance_model("res://assets/models/terminal_building.glb")
	if terminal:
		terminal.position = Vector3(0, 0.04, -26)
		terminal.scale = Vector3(4.4, 3.2, 2.8)
		add_child(terminal)

	# Warm amber architectural light strips on the terminal (glow at dusk/night/storm)
	var amber_mat := _material(Color(1.0, 0.68, 0.24), true, 0.3, 0.08)
	terminal_amber_lights.append(amber_mat)
	for x_off in [-24.0, -12.0, 0.0, 12.0, 24.0]:
		var strip := MeshInstance3D.new()
		var sbox := BoxMesh.new()
		sbox.size = Vector3(8.5, 0.55, 0.25)
		strip.mesh = sbox
		strip.position = Vector3(x_off, 5.2, -16.8)
		strip.material_override = amber_mat
		add_child(strip)

		var apron_lamp := MeshInstance3D.new()
		var lbox := BoxMesh.new()
		lbox.size = Vector3(2.2, 0.35, 0.35)
		apron_lamp.mesh = lbox
		apron_lamp.position = Vector3(x_off, 2.4, -16.8)
		apron_lamp.material_override = amber_mat
		add_child(apron_lamp)

	var tower := _instance_model("res://assets/models/control_tower.glb")
	if tower:
		tower.position = Vector3(46, 0.04, -25)
		tower.scale = Vector3(1.5, 1.5, 1.5)
		add_child(tower)

	var tower_amber := _material(Color(1.0, 0.72, 0.28), true, 0.3, 0.12)
	terminal_amber_lights.append(tower_amber)
	var tower_ring := MeshInstance3D.new()
	var t_cyl := CylinderMesh.new()
	t_cyl.top_radius = 4.1
	t_cyl.bottom_radius = 4.1
	t_cyl.height = 0.45
	tower_ring.mesh = t_cyl
	tower_ring.position = Vector3(46, 25.8, -25)
	tower_ring.material_override = tower_amber
	add_child(tower_ring)

	tower_radar = Node3D.new()
	tower_radar.position = Vector3(46, 31.2, -25)
	add_child(tower_radar)

	var dish := MeshInstance3D.new()
	var dbox := BoxMesh.new()
	dbox.size = Vector3(3.6, 0.6, 0.4)
	dish.mesh = dbox
	dish.material_override = _material(Color(0.85, 0.92, 0.98), true, 0.3, 0.6)
	tower_radar.add_child(dish)

	var beacon := MeshInstance3D.new()
	var bs := SphereMesh.new()
	bs.radius = 0.45
	beacon.mesh = bs
	beacon.position = Vector3(0, 0.8, 0)
	beacon.material_override = _material(Color(1.0, 0.25, 0.2), true, 0.2, 2.0)
	tower_radar.add_child(beacon)

func _create_gates() -> void:
	var gate_classes := ["S/M/L", "S/M/L", "S/M", "S/M", "S", "S"]
	for i in range(6):
		var gx := GATE_X[i]
		var gate_id := "G%d" % (i + 1)

		var pad := MeshInstance3D.new()
		var pbox := BoxMesh.new()
		pbox.size = Vector3(9.0, 0.03, 11.0)
		pad.mesh = pbox
		pad.position = Vector3(gx, 0.05, GATE_Z)
		pad.material_override = _material(Color(0.28, 0.31, 0.34), false, 0.85)
		add_child(pad)

		# Clickable collider for 3D gate selection
		var body := StaticBody3D.new()
		body.position = Vector3(gx, 0.4, GATE_Z)
		body.set_meta("gate_idx", i)
		var col := CollisionShape3D.new()
		var cshape := BoxShape3D.new()
		cshape.size = Vector3(9.5, 1.0, 11.5)
		col.shape = cshape
		body.add_child(col)
		add_child(body)

		var lead := MeshInstance3D.new()
		var lbox := BoxMesh.new()
		lbox.size = Vector3(0.25, 0.02, 11.0)
		lead.mesh = lbox
		lead.position = Vector3(gx, 0.07, GATE_Z + 1.5)
		lead.material_override = _material(Color(0.95, 0.78, 0.20))
		add_child(lead)

		var status_strip := MeshInstance3D.new()
		var sbox := BoxMesh.new()
		sbox.size = Vector3(7.6, 0.04, 0.45)
		status_strip.mesh = sbox
		status_strip.position = Vector3(gx, 0.08, GATE_Z - 5.2)
		var mat := _material(Color(0.2, 0.9, 0.5), true, 0.3, 1.2)
		status_strip.material_override = mat
		add_child(status_strip)
		gate_markers[gate_id] = mat

		var label_3d := Label3D.new()
		label_3d.text = "%s (%s)" % [gate_id, gate_classes[i]]
		label_3d.position = Vector3(gx, 2.2, GATE_Z - 6.0)
		label_3d.font_size = 30
		label_3d.outline_size = 6
		label_3d.modulate = Color(0.92, 0.96, 1.0)
		label_3d.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		add_child(label_3d)

func _create_jet_bridges() -> void:
	for i in range(6):
		var bridge := _instance_model("res://assets/models/jet_bridge.glb")
		if bridge:
			bridge.position = Vector3(GATE_X[i] + 2.8, 0.05, -14.2)
			bridge.scale = Vector3(0.75, 0.75, 0.75)
			add_child(bridge)

func _create_passengers() -> void:
	var char_paths := [
		"res://assets/models/characters/Ultimate Animated Character Pack/glTF/Casual_Male.gltf",
		"res://assets/models/characters/Ultimate Animated Character Pack/glTF/Casual_Female.gltf",
		"res://assets/models/characters/Ultimate Animated Character Pack/glTF/Casual2_Male.gltf",
		"res://assets/models/characters/Ultimate Animated Character Pack/glTF/Casual2_Female.gltf",
	]
	var spots := [
		Vector3(-22, 0.05, -36), Vector3(-15, 0.05, -38), Vector3(-4, 0.05, -36),
		Vector3(8, 0.05, -37), Vector3(18, 0.05, -36), Vector3(26, 0.05, -38),
	]
	for i in range(spots.size()):
		var person := _instance_model(char_paths[i % char_paths.size()])
		if person:
			person.position = spots[i]
			person.scale = Vector3(0.85, 0.85, 0.85)
			person.rotation_degrees.y = float((i * 55) % 360)
			add_child(person)

func _create_parked_vehicles() -> void:
	var truck_paths: Array[String] = [
		"res://assets/models/fuel_truck.glb",
		"res://assets/models/baggage_tug.glb",
		"res://assets/models/follow_me_car.glb",
		"res://assets/models/pushback_tractor.glb",
		"res://assets/models/fire_truck.glb",
	]
	for i in range(truck_paths.size()):
		var vehicle := _instance_model(truck_paths[i])
		if vehicle:
			vehicle.position = Vector3(-56 + i * 10, 0.05, -40)
			vehicle.scale = Vector3(1.1, 1.1, 1.1)
			add_child(vehicle)

func _create_parking_lots() -> void:
	for x in [-72.0, 72.0]:
		var lot := MeshInstance3D.new()
		var lbox := BoxMesh.new()
		lbox.size = Vector3(26, 0.04, 16)
		lot.mesh = lbox
		lot.position = Vector3(x, 0.03, -38)
		lot.material_override = _material(Color(0.24, 0.26, 0.28), false, 0.9)
		add_child(lot)

		for i in range(6):
			var bay := MeshInstance3D.new()
			var bbox := BoxMesh.new()
			bbox.size = Vector3(0.18, 0.02, 12)
			bay.mesh = bbox
			bay.position = Vector3(x - 10 + i * 4.0, 0.06, -38)
			bay.material_override = _material(Color(0.88, 0.88, 0.84))
			add_child(bay)

func _create_trees() -> void:
	var tree_models := [
		"res://assets/models/nature/kenney_nature-kit/Models/GLTF format/tree_oak.glb",
		"res://assets/models/nature/kenney_nature-kit/Models/GLTF format/tree_pineDefaultA.glb",
		"res://assets/models/nature/kenney_nature-kit/Models/GLTF format/tree_pineTallA.glb",
		"res://assets/models/nature/kenney_nature-kit/Models/GLTF format/tree_simple.glb",
		"res://assets/models/nature/kenney_nature-kit/Models/GLTF format/tree_detailed.glb",
		"res://assets/models/nature/kenney_nature-kit/Models/GLTF format/tree_tall.glb",
	]
	var bush_models := [
		"res://assets/models/nature/kenney_nature-kit/Models/GLTF format/plant_bush.glb",
		"res://assets/models/nature/kenney_nature-kit/Models/GLTF format/plant_bushLarge.glb",
		"res://assets/models/nature/kenney_nature-kit/Models/GLTF format/grass_large.glb",
		"res://assets/models/nature/kenney_nature-kit/Models/GLTF format/flower_yellowA.glb",
	]
	var rock_model := "res://assets/models/nature/kenney_nature-kit/Models/GLTF format/rock_largeA.glb"

	var rng := RandomNumberGenerator.new()
	rng.seed = 2026

	var zones := [
		Rect2(-180, -65, 70, 80),
		Rect2(110, -65, 70, 80),
		Rect2(-180, 76, 360, 65),
		Rect2(-90, -62, 180, 10),
	]
	var idx := 0
	for zone in zones:
		var count := 26 if zone.size.x > 200 else 16
		for _i in range(count):
			var px := rng.randf_range(zone.position.x, zone.position.x + zone.size.x)
			var pz := rng.randf_range(zone.position.y, zone.position.y + zone.size.y)
			var tree := _instance_model(tree_models[idx % tree_models.size()])
			if tree:
				var s := rng.randf_range(2.6, 4.2)
				tree.position = Vector3(px, 0.0, pz)
				tree.scale = Vector3(s, s, s)
				tree.rotation_degrees.y = rng.randf_range(0.0, 360.0)
				add_child(tree)
			if idx % 2 == 0:
				var bush := _instance_model(bush_models[idx % bush_models.size()])
				if bush:
					var bs := rng.randf_range(3.2, 5.0)
					bush.position = Vector3(px + rng.randf_range(-3.0, 3.0), 0.0, pz + rng.randf_range(-3.0, 3.0))
					bush.scale = Vector3(bs, bs, bs)
					add_child(bush)
			if idx % 7 == 0:
				var rock := _instance_model(rock_model)
				if rock:
					var rs := rng.randf_range(2.5, 4.0)
					rock.position = Vector3(px + rng.randf_range(-4.0, 4.0), 0.0, pz + rng.randf_range(-4.0, 4.0))
					rock.scale = Vector3(rs, rs, rs)
					rock.rotation_degrees.y = rng.randf_range(0.0, 360.0)
					add_child(rock)
			idx += 1

func _create_horizon_hills() -> void:
	var hill_mat := _material(Color(0.20, 0.35, 0.25), false, 0.95)
	var rng := RandomNumberGenerator.new()
	rng.seed = 9001
	var hill_spots := [
		Vector3(-190, -2, -135), Vector3(-110, -2, -150), Vector3(0, -2, -155),
		Vector3(115, -2, -148), Vector3(195, -2, -132),
		Vector3(-180, -2, 150), Vector3(-80, -2, 158), Vector3(60, -2, 155), Vector3(175, -2, 148),
	]
	for pos in hill_spots:
		var hill := MeshInstance3D.new()
		var cyl := CylinderMesh.new()
		cyl.top_radius = rng.randf_range(10.0, 18.0)
		cyl.bottom_radius = rng.randf_range(34.0, 52.0)
		cyl.height = rng.randf_range(14.0, 26.0)
		cyl.radial_segments = 7
		hill.mesh = cyl
		hill.position = pos + Vector3(0, cyl.height * 0.4, 0)
		hill.material_override = hill_mat
		add_child(hill)

func _create_clouds() -> void:
	var cloud_mat := _material(Color(0.84, 0.88, 0.93), false, 1.0)
	var rng := RandomNumberGenerator.new()
	rng.seed = 777
	for i in range(9):
		var cluster := Node3D.new()
		cluster.position = Vector3(rng.randf_range(-160.0, 160.0), rng.randf_range(44.0, 58.0), rng.randf_range(-110.0, 95.0))
		for j in range(3):
			var puff := MeshInstance3D.new()
			var s := SphereMesh.new()
			s.radius = rng.randf_range(4.5, 7.5)
			s.radial_segments = 8
			s.rings = 5
			puff.mesh = s
			puff.position = Vector3((j - 1) * 5.0, rng.randf_range(-1.0, 1.5), rng.randf_range(-2.0, 2.0))
			puff.scale = Vector3(1.4, 0.65, 1.1)
			puff.material_override = cloud_mat
			cluster.add_child(puff)
		add_child(cluster)
		clouds.append(cluster)

func _update_clouds(delta: float) -> void:
	for c in clouds:
		c.position.x += delta * 2.2
		if c.position.x > 190.0:
			c.position.x = -190.0

func _create_rain_particles() -> void:
	rain_particles = GPUParticles3D.new()
	rain_particles.position = Vector3(0, 42, 10)
	rain_particles.amount = 900
	rain_particles.lifetime = 1.1
	rain_particles.emitting = false

	var pmat := ParticleProcessMaterial.new()
	pmat.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pmat.emission_box_extents = Vector3(110, 2, 85)
	pmat.direction = Vector3(0.25, -1.0, 0.0)
	pmat.spread = 4.0
	pmat.initial_velocity_min = 42.0
	pmat.initial_velocity_max = 52.0
	rain_particles.process_material = pmat

	var drop := BoxMesh.new()
	drop.size = Vector3(0.06, 1.6, 0.06)
	rain_particles.draw_pass_1 = drop
	rain_particles.material_override = _material(Color(0.65, 0.80, 0.95, 0.65), true, 0.2, 0.4)
	add_child(rain_particles)

func _spawn_touchdown_smoke(pos: Vector3) -> void:
	var smoke := GPUParticles3D.new()
	smoke.position = pos + Vector3(0, 0.3, 0)
	smoke.amount = 18
	smoke.lifetime = 0.7
	smoke.one_shot = true
	smoke.explosiveness = 0.95
	var pmat := ParticleProcessMaterial.new()
	pmat.direction = Vector3(-1, 0.4, 0)
	pmat.spread = 45.0
	pmat.initial_velocity_min = 3.0
	pmat.initial_velocity_max = 7.0
	smoke.process_material = pmat
	var puff := SphereMesh.new()
	puff.radius = 0.55
	smoke.draw_pass_1 = puff
	smoke.material_override = _material(Color(0.9, 0.92, 0.94), false, 0.95)
	add_child(smoke)
	smoke.emitting = true
	get_tree().create_timer(1.5).timeout.connect(smoke.queue_free)

func _create_camera() -> void:
	camera = Camera3D.new()
	camera.current = true
	camera.fov = 42.0
	add_child(camera)
	_update_camera_transform()

func _update_camera_transform() -> void:
	if not camera:
		return
	var yaw_rad := deg_to_rad(cam_yaw)
	var pitch_rad := deg_to_rad(cam_pitch)
	var offset := Vector3(
		cos(pitch_rad) * sin(yaw_rad),
		-sin(pitch_rad),
		cos(pitch_rad) * cos(yaw_rad)
	) * cam_distance
	camera.position = cam_target + offset
	camera.look_at(cam_target, Vector3.UP)

func _set_camera_preset(preset: String) -> void:
	_play_sfx(sfx_click)
	match preset:
		"global":
			cam_target = Vector3(0, 0, 8)
			cam_yaw = 38.0
			cam_pitch = -38.0
			cam_distance = 135.0
		"tower":
			cam_target = Vector3(0, 2, 0)
			cam_yaw = 135.0
			cam_pitch = -22.0
			cam_distance = 85.0
		"runways":
			cam_target = Vector3(-10, 0, 38)
			cam_yaw = -55.0
			cam_pitch = -30.0
			cam_distance = 105.0
	_update_camera_transform()

# ==============================================================================
# UI & HUD
# ==============================================================================

func _create_ui() -> void:
	var canvas := CanvasLayer.new()
	add_child(canvas)

	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	canvas.add_child(root)

	# --- Top Bar ---
	var top_bar := PanelContainer.new()
	top_bar.anchor_left = 0.5
	top_bar.anchor_right = 0.5
	top_bar.offset_left = -465
	top_bar.offset_right = 465
	top_bar.offset_top = 12
	top_bar.offset_bottom = 66
	_style_panel(top_bar, Color(0.05, 0.10, 0.16, 0.90))
	root.add_child(top_bar)

	var top_row := HBoxContainer.new()
	top_row.alignment = BoxContainer.ALIGNMENT_CENTER
	top_row.add_theme_constant_override("separation", 14)
	top_bar.add_child(top_row)

	level_label = _make_label("Nível 1: Manhã Calma", 15, true, Color(0.95, 0.85, 0.45))
	score_label = _make_label("Jogador: 0", 15, true, Color(0.45, 0.92, 0.68))
	ai_score_label = _make_label("IA Rival: 0", 15, true, Color(0.68, 0.76, 1.0))
	safety_label = _make_label("Segurança: 100%", 15, true, Color(0.45, 0.82, 1.0))
	time_label = _make_label("08:00  |  1x", 15, true, Color(0.90, 0.94, 1.0))
	for lbl in [level_label, score_label, ai_score_label, safety_label, time_label]:
		lbl.custom_minimum_size = Vector2(160, 36)
		lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		top_row.add_child(lbl)

	# --- Floating Toast Alert ---
	toast_panel = PanelContainer.new()
	toast_panel.anchor_left = 0.5
	toast_panel.anchor_right = 0.5
	toast_panel.offset_left = -280
	toast_panel.offset_right = 280
	toast_panel.offset_top = 74
	toast_panel.offset_bottom = 112
	toast_panel.visible = false
	_style_panel(toast_panel, Color(0.45, 0.12, 0.14, 0.94))
	root.add_child(toast_panel)
	toast_label = _make_label("", 14, true, Color(1.0, 0.94, 0.90))
	toast_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	toast_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	toast_panel.add_child(toast_label)

	# --- Left Flight Dispatch Panel ---
	var left_panel := PanelContainer.new()
	left_panel_ref = left_panel
	left_panel.offset_left = 14
	left_panel.offset_top = 80
	left_panel.offset_right = 342
	left_panel.offset_bottom = 615
	_style_panel(left_panel, Color(0.05, 0.10, 0.16, 0.90))
	root.add_child(left_panel)

	var left_col := VBoxContainer.new()
	left_col.add_theme_constant_override("separation", 8)
	left_panel.add_child(left_col)

	var header_row := HBoxContainer.new()
	left_col.add_child(header_row)

	var title := _make_label("TRÁFEGO AÉREO (RADAR)", 15, true, Color(0.55, 0.85, 1.0))
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	title.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	header_row.add_child(title)

	radar_toggle_btn = _make_button("◀", Color(0.14, 0.24, 0.36))
	radar_toggle_btn.custom_minimum_size = Vector2(38, 30)
	radar_toggle_btn.pressed.connect(_toggle_radar_panel)
	header_row.add_child(radar_toggle_btn)

	left_body_col = VBoxContainer.new()
	left_body_col.add_theme_constant_override("separation", 8)
	left_col.add_child(left_body_col)

	flight_list = ItemList.new()
	flight_list.custom_minimum_size = Vector2(304, 175)
	if font_regular:
		flight_list.add_theme_font_override("font", font_regular)
	flight_list.add_theme_font_size_override("font_size", 14)
	flight_list.item_selected.connect(_on_flight_selected)
	left_body_col.add_child(flight_list)

	# --- Selected Flight Card ---
	var card_panel := PanelContainer.new()
	_style_panel(card_panel, Color(0.08, 0.15, 0.24, 0.95))
	left_body_col.add_child(card_panel)
	var card_col := VBoxContainer.new()
	card_col.add_theme_constant_override("separation", 4)
	card_panel.add_child(card_col)

	card_title = _make_label("Nenhum voo selecionado", 14, true, Color(0.95, 0.97, 1.0))
	card_col.add_child(card_title)
	card_fuel_bar = ProgressBar.new()
	card_fuel_bar.custom_minimum_size = Vector2(280, 14)
	card_fuel_bar.max_value = 35.0
	card_fuel_bar.value = 0.0
	card_fuel_bar.show_percentage = false
	card_col.add_child(card_fuel_bar)
	card_compat = _make_label("Clique num avião no radar ou no 3D.", 12, false, Color(0.75, 0.85, 0.95))
	card_col.add_child(card_compat)

	var rwy_row := HBoxContainer.new()
	left_body_col.add_child(rwy_row)
	var rwy_lbl := _make_label("Pista:", 14, true)
	rwy_lbl.custom_minimum_size = Vector2(80, 30)
	rwy_row.add_child(rwy_lbl)
	runway_option = OptionButton.new()
	runway_option.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	runway_option.add_item("RWY-09L (S/M/L)")
	runway_option.add_item("RWY-27R (S/M)")
	runway_option.item_selected.connect(func(_idx: int):
		if tutorial_active and tutorial_step == 2:
			_set_tutorial_step(3)
		_request_taxi_route_preview()
	)
	rwy_row.add_child(runway_option)

	var gate_row := HBoxContainer.new()
	left_body_col.add_child(gate_row)
	var gate_lbl := _make_label("Portão:", 14, true)
	gate_lbl.custom_minimum_size = Vector2(80, 30)
	gate_row.add_child(gate_lbl)
	gate_option = OptionButton.new()
	gate_option.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	for gt in ["G1 (S/M/L)", "G2 (S/M/L)", "G3 (S/M)", "G4 (S/M)", "G5 (S)", "G6 (S)"]:
		gate_option.add_item(gt)
	gate_option.item_selected.connect(func(_idx: int):
		if tutorial_active and tutorial_step == 2:
			_set_tutorial_step(3)
		_request_taxi_route_preview()
	)
	gate_row.add_child(gate_option)

	var btn_row := HBoxContainer.new()
	btn_row.add_theme_constant_override("separation", 8)
	left_body_col.add_child(btn_row)

	var assign_btn := _make_button("Atribuir Voo", Color(0.14, 0.48, 0.72))
	assign_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	assign_btn.pressed.connect(_assign_selected_flight)
	btn_row.add_child(assign_btn)

	var auto_btn := _make_button("Auto IA", Color(0.16, 0.56, 0.42))
	auto_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	auto_btn.pressed.connect(_auto_assign_next_flight)
	btn_row.add_child(auto_btn)

	status_label = _make_label("Clique num voo no radar (ou no 3D) para atribuir.", 13, false, Color(0.85, 0.90, 0.95))
	status_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	status_label.custom_minimum_size = Vector2(300, 52)
	left_body_col.add_child(status_label)

	# --- Right Tower Status Panel ---
	var right_panel := PanelContainer.new()
	right_panel.anchor_left = 1.0
	right_panel.anchor_right = 1.0
	right_panel.offset_left = -265
	right_panel.offset_right = -14
	right_panel.offset_top = 80
	right_panel.offset_bottom = 295
	_style_panel(right_panel, Color(0.05, 0.10, 0.16, 0.90))
	root.add_child(right_panel)

	var r_col := VBoxContainer.new()
	r_col.add_theme_constant_override("separation", 6)
	right_panel.add_child(r_col)
	var r_title := _make_label("CONTROLO DA TORRE", 15, true, Color(0.55, 0.85, 1.0))
	r_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	r_col.add_child(r_title)

	for txt in ["Clima: Sol Limpo", "Vento: 18 km/h", "RWY-09L: Livre", "RWY-27R: Livre"]:
		var l := _make_label("• " + txt, 13)
		r_col.add_child(l)
		tower_info_labels.append(l)

	route_hud_label = _make_label("• Rota: A* (w=1.0) | Pronto", 12, true, Color(0.20, 0.95, 0.78))
	route_hud_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	r_col.add_child(route_hud_label)

	# --- Bottom Control Bar ---
	var bottom_bar := PanelContainer.new()
	bottom_bar_ref = bottom_bar
	bottom_bar.anchor_left = 0.5
	bottom_bar.anchor_right = 0.5
	bottom_bar.anchor_top = 1.0
	bottom_bar.anchor_bottom = 1.0
	bottom_bar.offset_left = -485
	bottom_bar.offset_right = 485
	bottom_bar.offset_top = -72
	bottom_bar.offset_bottom = -14
	_style_panel(bottom_bar, Color(0.04, 0.09, 0.14, 0.92))
	root.add_child(bottom_bar)

	var b_row := HBoxContainer.new()
	b_row.alignment = BoxContainer.ALIGNMENT_CENTER
	b_row.add_theme_constant_override("separation", 8)
	bottom_bar.add_child(b_row)

	pause_button = _make_button("Pausa", Color(0.32, 0.24, 0.28))
	pause_button.pressed.connect(_toggle_pause)
	b_row.add_child(pause_button)

	speed_button = _make_button("Vel: 1x", Color(0.18, 0.30, 0.44))
	speed_button.pressed.connect(_cycle_speed)
	b_row.add_child(speed_button)

	weather_button = _make_button("Clima: Sol", Color(0.18, 0.30, 0.44))
	weather_button.pressed.connect(_cycle_weather)
	b_row.add_child(weather_button)

	mode_button = _make_button("Modo: Jogador", Color(0.16, 0.44, 0.38))
	mode_button.pressed.connect(_toggle_demo_mode)
	b_row.add_child(mode_button)

	var cam_global := _make_button("Global", Color(0.15, 0.25, 0.36))
	cam_global.pressed.connect(func(): _set_camera_preset("global"))
	b_row.add_child(cam_global)

	var cam_tower := _make_button("Torre", Color(0.15, 0.25, 0.36))
	cam_tower.pressed.connect(func(): _set_camera_preset("tower"))
	b_row.add_child(cam_tower)

	var cam_rwy := _make_button("Pistas", Color(0.15, 0.25, 0.36))
	cam_rwy.pressed.connect(func(): _set_camera_preset("runways"))
	b_row.add_child(cam_rwy)

	var f1_btn := _make_button("F1 IA", Color(0.28, 0.22, 0.48))
	f1_btn.pressed.connect(_toggle_defense_panel)
	b_row.add_child(f1_btn)

	var tut_btn := _make_button("? Tutorial", Color(0.42, 0.32, 0.14))
	tut_btn.pressed.connect(_start_tutorial)
	b_row.add_child(tut_btn)

	# --- F1 Defense Panel (5 AI Domains) ---
	defense_panel = PanelContainer.new()
	defense_panel.anchor_left = 1.0
	defense_panel.anchor_right = 1.0
	defense_panel.anchor_top = 0.5
	defense_panel.anchor_bottom = 0.5
	defense_panel.offset_left = -435
	defense_panel.offset_right = -14
	defense_panel.offset_top = -140
	defense_panel.offset_bottom = 250
	defense_panel.visible = false
	_style_panel(defense_panel, Color(0.04, 0.08, 0.14, 0.95))
	root.add_child(defense_panel)

	var d_col := VBoxContainer.new()
	d_col.add_theme_constant_override("separation", 6)
	defense_panel.add_child(d_col)
	d_col.add_child(_make_label("PAINEL DE DEFESA IA (F1)", 15, true, Color(0.60, 0.86, 1.0)))

	var tabs := TabContainer.new()
	tabs.size_flags_vertical = Control.SIZE_EXPAND_FILL
	d_col.add_child(tabs)

	# Tab 1: Pesquisa (NetworkX)
	var tab_search := VBoxContainer.new()
	tab_search.name = "Pesquisa"
	tab_search.add_theme_constant_override("separation", 8)
	tabs.add_child(tab_search)
	tab_search.add_child(_make_label("Algoritmo de Rota (Taxiways):", 13, true))
	f1_algo_option = OptionButton.new()
	for alg in ["A* (Weighted)", "Dijkstra (UCS)", "Greedy Best-First", "BFS", "DFS"]:
		f1_algo_option.add_item(alg)
	f1_algo_option.item_selected.connect(_on_f1_search_changed)
	tab_search.add_child(f1_algo_option)

	f1_weight_label = _make_label("Peso Heurístico w = 1.0", 13, true, Color(0.75, 0.92, 1.0))
	tab_search.add_child(f1_weight_label)
	var w_slider := HSlider.new()
	w_slider.min_value = 0.0
	w_slider.max_value = 3.0
	w_slider.step = 0.1
	w_slider.value = 1.0
	w_slider.value_changed.connect(_on_f1_weight_changed)
	tab_search.add_child(w_slider)

	f1_search_stats = _make_label("Nós expandidos: — | Custo: — | Tempo: — ms", 13, false, Color(0.85, 0.92, 0.96))
	f1_search_stats.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	tab_search.add_child(f1_search_stats)

	# Tab 2: CSP & Regras (OR-Tools + Forward Chaining)
	var tab_csp := VBoxContainer.new()
	tab_csp.name = "CSP & Regras"
	tab_csp.add_theme_constant_override("separation", 6)
	tabs.add_child(tab_csp)

	var chk_sep := CheckBox.new()
	chk_sep.text = "Restrição: Separação mínima de pista"
	chk_sep.button_pressed = true
	chk_sep.toggled.connect(func(v: bool): csp_enforce_separation = v)
	tab_csp.add_child(chk_sep)

	var chk_cls := CheckBox.new()
	chk_cls.text = "Restrição R4: Compatibilidade S/M/L"
	chk_cls.button_pressed = true
	chk_cls.toggled.connect(func(v: bool): csp_enforce_class = v)
	tab_csp.add_child(chk_cls)

	var chk_r1 := CheckBox.new()
	chk_r1.text = "Regra R1: Vento > 45 km/h interdita RWY-27R"
	chk_r1.button_pressed = true
	chk_r1.toggled.connect(func(v: bool): logic_enforce_r1 = v)
	tab_csp.add_child(chk_r1)

	var btn_storm := _make_button("Forçar Tempestade (R1)", Color(0.55, 0.20, 0.22))
	btn_storm.pressed.connect(func():
		weather_mode = 3
		_apply_weather_visuals()
	)
	tab_csp.add_child(btn_storm)

	var btn_reorg := _make_button("Reorganizar IA (CSP)", Color(0.16, 0.48, 0.62))
	btn_reorg.pressed.connect(_auto_assign_next_flight)
	tab_csp.add_child(btn_reorg)

	# Tab 3: Agente & Prova ("Porquê esta decisão?")
	var tab_agent := VBoxContainer.new()
	tab_agent.name = "Agente & Prova"
	tab_agent.add_theme_constant_override("separation", 6)
	tabs.add_child(tab_agent)

	f1_agent_state = _make_label("Agente Torre: A aguardar percepção...", 13, true, Color(0.55, 0.90, 0.78))
	f1_agent_state.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	tab_agent.add_child(f1_agent_state)

	var btn_why := _make_button("Porquê esta decisão?", Color(0.28, 0.36, 0.58))
	btn_why.pressed.connect(_on_why_decision_pressed)
	tab_agent.add_child(btn_why)

	f1_proof_label = _make_label("Selecione um voo ou execute Auto IA para ver a prova.", 12, false, Color(0.86, 0.91, 0.96))
	f1_proof_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	tab_agent.add_child(f1_proof_label)

	# Tab 4: Modelo ML (Scikit-learn)
	var tab_ml := VBoxContainer.new()
	tab_ml.name = "Modelo ML"
	tab_ml.add_theme_constant_override("separation", 6)
	tabs.add_child(tab_ml)
	f1_ml_label = _make_label(
		"Classificador: DecisionTreeClassifier (Risco de Atraso)\n" +
		"Regressão: RandomForestRegressor (Atraso em min)\n" +
		"Adaptação: Perfil do Jogador (Iniciante/Intermédio/Avançado)\n\n" +
		"Estado: A aguardar ligação ao backend Python (/api/ml-metrics).",
		12, false, Color(0.86, 0.91, 0.96)
	)
	f1_ml_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	tab_ml.add_child(f1_ml_label)

	# --- End of Level Result Modal ---
	result_panel = PanelContainer.new()
	result_panel.anchor_left = 0.5
	result_panel.anchor_right = 0.5
	result_panel.anchor_top = 0.5
	result_panel.anchor_bottom = 0.5
	result_panel.offset_left = -220
	result_panel.offset_right = 220
	result_panel.offset_top = -140
	result_panel.offset_bottom = 140
	result_panel.visible = false
	_style_panel(result_panel, Color(0.04, 0.09, 0.15, 0.96))
	root.add_child(result_panel)

	var res_col := VBoxContainer.new()
	res_col.alignment = BoxContainer.ALIGNMENT_CENTER
	res_col.add_theme_constant_override("separation", 12)
	result_panel.add_child(res_col)

	result_title = _make_label("TURNO CONCLUÍDO!", 22, true, Color(0.45, 0.95, 0.65))
	result_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	res_col.add_child(result_title)

	result_body = _make_label("", 15, false, Color(0.90, 0.94, 0.98))
	result_body.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	result_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	res_col.add_child(result_body)

	result_btn = _make_button("Próximo Nível", Color(0.16, 0.56, 0.42))
	result_btn.pressed.connect(_on_result_button_pressed)
	res_col.add_child(result_btn)

	# --- Start Menu Overlay ---
	menu_panel = PanelContainer.new()
	menu_panel.anchor_left = 0.5
	menu_panel.anchor_right = 0.5
	menu_panel.anchor_top = 0.5
	menu_panel.anchor_bottom = 0.5
	menu_panel.offset_left = -270
	menu_panel.offset_right = 270
	menu_panel.offset_top = -175
	menu_panel.offset_bottom = 175
	_style_panel(menu_panel, Color(0.03, 0.08, 0.14, 0.95))
	root.add_child(menu_panel)

	var m_col := VBoxContainer.new()
	m_col.alignment = BoxContainer.ALIGNMENT_CENTER
	m_col.add_theme_constant_override("separation", 12)
	menu_panel.add_child(m_col)

	var m_title := _make_label("AIRPORT MANAGER 3D", 28, true, Color(0.45, 0.88, 1.0))
	m_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	m_col.add_child(m_title)

	var m_sub := _make_label(
		"Gestão Táctica de Tráfego Aéreo, Pistas e Portões.\n" +
		"Evite colisões, gerencie emergências e vença o Agente IA!",
		14, false, Color(0.84, 0.90, 0.96)
	)
	m_sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	m_sub.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	m_col.add_child(m_sub)

	var m_btn_play := _make_button("Iniciar — Modo Jogador (vs IA)", Color(0.14, 0.52, 0.78))
	m_btn_play.custom_minimum_size = Vector2(320, 46)
	m_btn_play.pressed.connect(func(): _begin_game(false))
	m_col.add_child(m_btn_play)

	var m_btn_demo := _make_button("Modo Demonstração (IA Autónoma)", Color(0.16, 0.54, 0.40))
	m_btn_demo.custom_minimum_size = Vector2(320, 46)
	m_btn_demo.pressed.connect(func(): _begin_game(true))
	m_col.add_child(m_btn_demo)

	var m_hint := _make_label("Atalhos: Espaço (Pausa) | Enter (Atribuir) | F1 (Regras)", 12, false, Color(0.65, 0.76, 0.86))
	m_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	m_col.add_child(m_hint)

	# --- Interactive Guided Tutorial Overlay ---
	tutorial_panel = PanelContainer.new()
	tutorial_panel.anchor_left = 0.5
	tutorial_panel.anchor_right = 0.5
	tutorial_panel.offset_left = -260
	tutorial_panel.offset_right = 260
	tutorial_panel.offset_top = 118
	tutorial_panel.offset_bottom = 290
	tutorial_panel.visible = false
	_style_panel(tutorial_panel, Color(0.06, 0.11, 0.18, 0.96), Color(0.95, 0.76, 0.25, 0.90))
	root.add_child(tutorial_panel)

	var t_col := VBoxContainer.new()
	t_col.add_theme_constant_override("separation", 8)
	tutorial_panel.add_child(t_col)

	tutorial_title = _make_label("TUTORIAL (1/5)", 16, true, Color(1.0, 0.84, 0.35))
	t_col.add_child(tutorial_title)

	tutorial_body = _make_label("", 13, false, Color(0.90, 0.94, 0.98))
	tutorial_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	tutorial_body.custom_minimum_size = Vector2(480, 68)
	t_col.add_child(tutorial_body)

	var t_row := HBoxContainer.new()
	t_row.alignment = BoxContainer.ALIGNMENT_END
	t_row.add_theme_constant_override("separation", 10)
	t_col.add_child(t_row)

	var tut_skip := _make_button("Saltar Tutorial", Color(0.24, 0.26, 0.32))
	tut_skip.pressed.connect(func(): _finish_tutorial(true))
	t_row.add_child(tut_skip)

	tutorial_next_btn = _make_button("Próximo →", Color(0.18, 0.54, 0.42))
	tutorial_next_btn.pressed.connect(_on_tutorial_next_pressed)
	t_row.add_child(tutorial_next_btn)

func _make_label(text: String, size: int = 14, bold: bool = false, color: Color = Color.WHITE) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	var f := font_bold if bold else font_regular
	if f:
		l.add_theme_font_override("font", f)
	return l

func _make_button(text: String, bg: Color) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = Vector2(92, 40)
	if font_bold:
		b.add_theme_font_override("font", font_bold)
	b.add_theme_font_size_override("font_size", 14)
	var style := StyleBoxFlat.new()
	style.bg_color = bg
	style.corner_radius_top_left = 6
	style.corner_radius_top_right = 6
	style.corner_radius_bottom_left = 6
	style.corner_radius_bottom_right = 6
	style.content_margin_left = 10
	style.content_margin_right = 10
	b.add_theme_stylebox_override("normal", style)
	var hover := style.duplicate() as StyleBoxFlat
	hover.bg_color = bg.lightened(0.18)
	b.add_theme_stylebox_override("hover", hover)
	return b

func _style_panel(panel: PanelContainer, color: Color, border_color: Color = Color(0.28, 0.58, 0.80, 0.55)) -> void:
	var style := StyleBoxFlat.new()
	style.bg_color = color
	style.border_width_left = 2
	style.border_width_top = 2
	style.border_width_right = 2
	style.border_width_bottom = 2
	style.border_color = border_color
	style.corner_radius_top_left = 8
	style.corner_radius_top_right = 8
	style.corner_radius_bottom_left = 8
	style.corner_radius_bottom_right = 8
	style.content_margin_left = 10
	style.content_margin_right = 10
	style.content_margin_top = 8
	style.content_margin_bottom = 8
	panel.add_theme_stylebox_override("panel", style)

func _begin_game(is_demo: bool) -> void:
	_play_sfx(sfx_confirm)
	demo_mode = is_demo
	game_started = true
	is_paused = false
	if menu_panel:
		menu_panel.visible = false
	mode_button.text = "Modo: Demo IA" if demo_mode else "Modo: Jogador"
	_show_toast("Modo Demonstração IA activo!" if demo_mode else "Nível %d iniciado — Boa operação!" % current_level, Color(0.10, 0.36, 0.52, 0.94))
	if not demo_mode and not tutorial_completed:
		_start_tutorial()

func _start_tutorial() -> void:
	tutorial_active = true
	_set_tutorial_step(1)

func _set_tutorial_step(step: int) -> void:
	tutorial_step = step
	if not tutorial_panel:
		return
	tutorial_panel.visible = true
	_style_panel(left_panel_ref, Color(0.05, 0.10, 0.16, 0.90), Color(0.95, 0.76, 0.25, 0.95) if step <= 3 else Color(0.28, 0.58, 0.80, 0.55))
	_style_panel(bottom_bar_ref, Color(0.04, 0.09, 0.14, 0.92), Color(0.95, 0.76, 0.25, 0.95) if step == 5 else Color(0.28, 0.58, 0.80, 0.55))

	match step:
		1:
			tutorial_title.text = "PASSO 1/5 — Seleccionar um Voo no Radar"
			tutorial_body.text = "Os aviões a circular no céu aguardam autorização. Clique num voo na lista à esquerda (ou clique directamente num avião no 3D) para começar."
			tutorial_next_btn.text = "Próximo →"
		2:
			tutorial_title.text = "PASSO 2/5 — Escolher Pista e Portão Compatível"
			tutorial_body.text = "Veja o Cartão do Voo à esquerda: ele indica as pistas/portões aceites. No 3D, portões VERDES estão livres e VERMELHOS são incompatíveis. Escolha Pista e Portão."
			tutorial_next_btn.text = "Próximo →"
		3:
			tutorial_title.text = "PASSO 3/5 — Autorizar Aterragem"
			tutorial_body.text = "Clique em «Atribuir Voo» à esquerda (ou carregue em Enter). O avião vai aterrar na pista, seguir a linha luminosa até ao portão, reabastecer e descolar!"
			tutorial_next_btn.text = "Próximo →"
		4:
			tutorial_title.text = "PASSO 4/5 — Combustível, Emergências e Clima"
			tutorial_body.text = "Enquanto esperam no radar, os aviões gastam combustível (se chegar a 0m são desviados!). Dê prioridade a voos de Emergência (!) e lembre-se: em Tempestade a RWY-27R fecha."
			tutorial_next_btn.text = "Próximo →"
		5:
			tutorial_title.text = "PASSO 5/5 — Câmara, Velocidade e IA"
			tutorial_body.text = "Botão Direito orbita a câmara, Scroll faz zoom e WASD move o mapa. Use «Vel: 1x/2x/4x» para acelerar, «Auto IA» para ajuda ou «F1 IA» para os algoritmos."
			tutorial_next_btn.text = "Concluir ✓"

func _on_tutorial_next_pressed() -> void:
	_play_sfx(sfx_click)
	if tutorial_step < 5:
		_set_tutorial_step(tutorial_step + 1)
	else:
		_finish_tutorial(false)

func _finish_tutorial(skipped: bool) -> void:
	tutorial_active = false
	tutorial_step = 0
	if tutorial_panel:
		tutorial_panel.visible = false
	if left_panel_ref:
		_style_panel(left_panel_ref, Color(0.05, 0.10, 0.16, 0.90))
	if bottom_bar_ref:
		_style_panel(bottom_bar_ref, Color(0.04, 0.09, 0.14, 0.92))
	_save_tutorial_completed()
	_show_toast("Tutorial concluído! Bom controlo de tráfego!" if not skipped else "Tutorial fechado. Pode reabrir em «? Tutorial».", Color(0.12, 0.40, 0.36, 0.94))

func _toggle_pause() -> void:
	_play_sfx(sfx_click)
	is_paused = not is_paused
	pause_button.text = "Retomar" if is_paused else "Pausa"
	if is_paused:
		_show_toast("Simulação em Pausa (Espaço para retomar)", Color(0.38, 0.28, 0.12, 0.94))

func _toggle_demo_mode() -> void:
	_play_sfx(sfx_click)
	demo_mode = not demo_mode
	mode_button.text = "Modo: Demo IA" if demo_mode else "Modo: Jogador"
	_show_toast("Modo Demonstração IA ligado" if demo_mode else "Modo Jogador ligado", Color(0.12, 0.38, 0.34, 0.94))
	_update_ai_score_label()
	if game_started:
		_request_mirror_step()

func _show_toast(msg: String, bg: Color = Color(0.45, 0.12, 0.14, 0.94)) -> void:
	if not toast_panel or not toast_label:
		return
	toast_label.text = msg
	_style_panel(toast_panel, bg)
	toast_panel.visible = true
	toast_timer = 3.2

func _update_tower_live_info() -> void:
	if tower_info_labels.size() < 4:
		return
	var r09 := "Livre" if runway_times["09L"] <= 0.0 else ("Ocupada (%.1fs)" % runway_times["09L"])
	tower_info_labels[2].text = "• RWY-09L: %s" % r09
	if storm_active:
		tower_info_labels[3].text = "• RWY-27R: INTERDITA (R1)"
	else:
		var r27 := "Livre" if runway_times["27R"] <= 0.0 else ("Ocupada (%.1fs)" % runway_times["27R"])
		tower_info_labels[3].text = "• RWY-27R: %s" % r27
	if f1_agent_state:
		var radar_cnt := 0
		for f in flights:
			if f["state"] == "radar":
				radar_cnt += 1
		f1_agent_state.text = "Agente Torre | Radar: %d voos | Clima: %s | Algoritmo: %s (w=%.1f)" % [
			radar_cnt, "Tempestade" if storm_active else "Normal", search_algo, search_weight
		]

func _on_f1_search_changed(idx: int) -> void:
	_play_sfx(sfx_click)
	var algs := ["A*", "Dijkstra", "Greedy", "BFS", "DFS"]
	search_algo = algs[idx % algs.size()]
	_request_taxi_route_preview()

func _on_f1_weight_changed(val: float) -> void:
	search_weight = val
	if f1_weight_label:
		f1_weight_label.text = "Peso Heurístico w = %.1f" % val
	_request_taxi_route_preview()

func _update_f1_search_preview() -> void:
	# Compat: usado em pontos antigos; agora dispara pedido real ao backend.
	_request_taxi_route_preview()

func _request_taxi_route_preview() -> void:
	if not f1_search_stats:
		return
	var ctx := _current_route_context()
	if ctx.is_empty():
		f1_search_stats.text = "%s (w=%.1f) | Aguardando voo para calcular rota..." % [search_algo, search_weight]
		return
	_route_preview_active = true
	_mark_taxi_routes_dashed()
	var preview_flight: Dictionary = ctx.get("flight", {})
	var preview_context := {
		"purpose": "preview",
		"flight_id": str(preview_flight.get("id", ""))
	}
	var payload: Dictionary = RouteRequestBuilderScript.build_preview_payload(
		preview_flight,
		str(ctx.get("runway", "09L")),
		str(ctx.get("gate", "G1")),
		search_algo,
		search_weight,
		weather_mode,
		blocked_twy_segment,
		flights
	)
	f1_search_stats.text = "FONTE: A CONSULTAR MOTOR PYTHON... | %s (w=%.1f)" % [search_algo, search_weight]
	if backend_client == null:
		_apply_local_route_fallback(payload, "Backend não inicializado", preview_context)
	else:
		backend_client.request_taxi_route(payload, preview_context)

func _current_route_context() -> Dictionary:
	# 1) Voo selecionado tem prioridade (o utilizador escolhe o que quer ver).
	if selected_index >= 0 and selected_index < flights.size():
		var sel: Dictionary = flights[selected_index]
		var st := str(sel.get("state", ""))
		if st in ["approaching", "landing_roll", "taxi_in"] and sel.has("runway") and sel.has("gate"):
			_last_assigned_flight_id = str(sel.get("id", ""))
			return {"flight": sel, "runway": str(sel["runway"]), "gate": str(sel["gate"])}
		if st == "radar":
			_last_assigned_flight_id = ""
			var rwy := "09L" if int(runway_option.selected) == 0 else "27R"
			if str(sel.get("class", "S")) == "L":
				rwy = "09L"
			return {"flight": sel, "runway": rwy, "gate": "G%d" % (gate_option.selected + 1)}

	# 2) Sem selec??o: seguir o ?ltimo voo atribu?do/activo.
	if _last_assigned_flight_id != "":
		for f in flights:
			if f is Dictionary and str(f.get("id", "")) == _last_assigned_flight_id:
				var st2 := str(f.get("state", ""))
				if st2 in ["approaching", "landing_roll", "taxi_in"] and f.has("runway") and f.has("gate"):
					return {"flight": f, "runway": str(f["runway"]), "gate": str(f["gate"])}
				break
	for f in flights:
		if f is Dictionary and str(f.get("state", "")) in ["approaching", "landing_roll", "taxi_in"] and f.has("runway") and f.has("gate"):
			_last_assigned_flight_id = str(f.get("id", ""))
			return {"flight": f, "runway": str(f["runway"]), "gate": str(f["gate"])}

	# 3) Preview do primeiro voo em radar.
	for f in flights:
		if f is Dictionary and str(f.get("state", "")) == "radar":
			_last_assigned_flight_id = ""
			var rwy := "09L" if int(runway_option.selected) == 0 else "27R"
			if str(f.get("class", "S")) == "L":
				rwy = "09L"
			return {"flight": f, "runway": rwy, "gate": "G%d" % (gate_option.selected + 1)}
	_last_assigned_flight_id = ""
	return {}

func _on_backend_route_ready(result: Dictionary, context: Dictionary) -> void:
	if str(context.get("purpose", "")) == "departure":
		_store_departure_route(result, str(context.get("flight_id", "")))
		return
	_last_route_result = result
	_apply_route_result_to_ui(result, false, "", context)

func _on_backend_route_failed(reason: String, payload: Dictionary, context: Dictionary) -> void:
	if str(context.get("purpose", "")) == "departure":
		return # A saida usa _compute_departure_waypoints quando nao ha rota.
	_apply_local_route_fallback(payload, reason, context)

func _apply_route_result_to_ui(result: Dictionary, from_fallback: bool, reason: String = "", context: Dictionary = {}) -> void:
	var algo := str(result.get("algorithm", search_algo))
	var w := float(result.get("weight", search_weight))
	var nodes := int(result.get("nodes_expanded", 0))
	var tms := float(result.get("time_ms", 0.0))
	var dist := float(result.get("distance", 0.0))
	var cost := float(result.get("cost", 0.0))
	var found := bool(result.get("found", false))
	var source := "FALLBACK LOCAL" if from_fallback else "MOTOR PYTHON"
	var reason_txt := (" (%s)" % reason) if from_fallback and reason != "" else ""
	var dest_txt := str(result.get("destination", ""))
	if dest_txt == "":
		var pth: Array = result.get("path", [])
		if pth.size() > 0:
			dest_txt = str(pth[pth.size() - 1])
	var origin_txt := str(result.get("origin", ""))
	var flight_txt := ""
	var flight_id := str(context.get("flight_id", ""))
	if flight_id != "":
		flight_txt = " | Voo: %s" % flight_id
	if from_fallback:
		if found:
			if f1_search_stats:
				f1_search_stats.text = "FONTE: %s%s | %s (w=%.1f)%s | Dest: %s | Dist: %.1f | rota local" % [source, reason_txt, algo, w, flight_txt, dest_txt, dist]
		else:
			if f1_search_stats:
				f1_search_stats.text = "FONTE: %s%s | %s (w=%.1f)%s | Sem rota" % [source, reason_txt, algo, w, flight_txt]
	else:
		if found:
			if f1_search_stats:
				f1_search_stats.text = "FONTE: %s | %s (w=%.1f) %s->%s%s | Nós: %d | Dist: %.1f | Custo: %.1f | %.2f ms" % [source, algo, w, origin_txt, dest_txt, flight_txt, nodes, dist, cost, tms]
		else:
			if f1_search_stats:
				f1_search_stats.text = "FONTE: %s | %s (w=%.1f) %s->%s%s | Sem rota (nós: %d, %.2f ms)" % [source, algo, w, origin_txt, dest_txt, flight_txt, nodes, tms]
	var coords_raw: Variant = result.get("coordinates", [])
	var pts: Array = RouteRequestBuilderScript.parse_coordinates(coords_raw)
	if found and not pts.is_empty():
		var route_flight_id := flight_id
		if str(context.get("purpose", "")) != "preview" or not _flight_has_ready_taxi_route(flight_id):
			var route_key := "flight:" + route_flight_id if route_flight_id != "" else "preview"
			var previous_state: Dictionary = _route_visual_states.get(route_key, {})
			var was_dashed := bool(previous_state.get("dashed", false))
			var remove_passed := bool(previous_state.get("remove_passed", false))
			if str(context.get("purpose", "")) == "assignment" and was_dashed:
				remove_passed = true
			_draw_taxi_route(pts, algo, route_flight_id, 0, -1, Vector3.ZERO, was_dashed, remove_passed)
		if str(context.get("purpose", "")) == "assignment" and flight_id != "":
			for f in flights:
				if str(f.get("id", "")) != flight_id:
					continue
				var y_off: float = float(f.get("y_off", 1.0))
				var taxi_pts: Array = []
				for point in pts:
					taxi_pts.append(Vector3(point.x, y_off, point.z))
				f["backend_taxi_pts"] = taxi_pts
				f["taxi_route_status"] = "ready"
				f["taxi_route_algorithm"] = algo
				if str(f.get("state", "")) == "route_wait":
					f["state"] = "taxi_in"
					f["waypoints"] = taxi_pts
					f["wp_idx"] = 0
				break
	elif str(context.get("purpose", "")) == "assignment" and flight_id != "":
		for f in flights:
			if str(f.get("id", "")) == flight_id:
				f["taxi_route_status"] = "failed"
				if str(f.get("state", "")) == "route_wait":
					status_label.text = "Python não encontrou rota para %s; avião aguarda na pista." % flight_id
				break
	if route_hud_label:
		var algo_color := _get_algo_color(algo)
		if from_fallback:
			route_hud_label.text = "Rota: %s (w=%.1f)%s | [Local]" % [algo, w, (" " + flight_id) if flight_id != "" else ""]
		else:
			route_hud_label.text = "Rota: %s (w=%.1f) -> %s%s | %d nós | %.1fms [Python]" % [algo, w, dest_txt, (" " + flight_id) if flight_id != "" else "", nodes, tms]
		route_hud_label.add_theme_color_override("font_color", algo_color)
	_route_preview_active = false

func _request_taxi_route_for_assignment(flight: Dictionary, runway: String, gate: String) -> void:
	_last_assigned_flight_id = str(flight.get("id", ""))
	_route_preview_active = true
	_mark_taxi_routes_dashed()
	var payload: Dictionary = RouteRequestBuilderScript.build_preview_payload(
		flight, runway, gate, search_algo, search_weight, weather_mode, blocked_twy_segment, flights
	)
	var context := {"purpose": "assignment", "flight_id": _last_assigned_flight_id}
	flight["taxi_route_status"] = "pending"
	if backend_client == null:
		_apply_local_route_fallback(payload, "Backend não inicializado", context)
	else:
		backend_client.request_taxi_route(payload, context)

func _request_departure_route(flight: Dictionary) -> void:
	# Pedida ao chegar ao portao, para estar pronta quando acabar o servico.
	flight.erase("departure_pts")
	if backend_client == null:
		return
	var payload: Dictionary = RouteRequestBuilderScript.build_taxi_route_payload(
		str(flight["gate"]),
		RouteRequestBuilderScript.departure_node(str(flight["runway"])),
		search_algo, search_weight, weather_mode, blocked_twy_segment, flights
	)
	backend_client.request_taxi_route(payload, {"purpose": "departure", "flight_id": str(flight["id"])})

func _store_departure_route(result: Dictionary, flight_id: String) -> void:
	var pts: Array = RouteRequestBuilderScript.parse_coordinates(result.get("coordinates", []))
	if not bool(result.get("found", false)) or pts.is_empty():
		return
	for f in flights:
		if str(f.get("id", "")) == flight_id and str(f.get("state", "")) == "turnaround":
			var out_pts: Array = []
			for point in pts:
				out_pts.append(Vector3(point.x, float(f.get("y_off", 1.0)), point.z))
			f["departure_pts"] = out_pts
			f["taxi_route_algorithm"] = str(result.get("algorithm", search_algo))
			return

func _apply_local_route_fallback(payload: Dictionary, reason: String, context: Dictionary = {}) -> void:
	var flight: Dictionary = {}
	var flight_id := str(context.get("flight_id", ""))
	if flight_id != "":
		for candidate in flights:
			if str(candidate.get("id", "")) == flight_id:
				flight = candidate
				break
	var origin := str(payload.get("origin", "R09_E"))
	var destination := str(payload.get("destination", "G1"))
	var runway := "27R" if origin.begins_with("R27") else "09L"
	var gate := destination if destination in ["G1", "G2", "G3", "G4", "G5", "G6"] else "G1"
	var gate_idx := int(gate.substr(1, 1)) - 1
	var gx: float = GATE_X[gate_idx]
	var rwy_z: float = RUNWAY_Z[runway]
	var y_off := float(flight.get("y_off", 1.0))
	var pts := _compute_taxi_waypoints(rwy_z, gx, y_off)
	var dist := 0.0
	for i in range(pts.size() - 1):
		dist += pts[i].distance_to(pts[i + 1])
	var coordinates: Array = []
	for point in pts:
		coordinates.append([point.x, point.z])
	var fallback_result := {
		"algorithm": search_algo,
		"weight": search_weight,
		"nodes_expanded": pts.size(),
		"time_ms": 0.0,
		"distance": dist,
		"cost": dist,
		"found": true,
		"coordinates": coordinates,
	}
	if not flight.is_empty():
		flight["backend_taxi_pts"] = pts
		flight["taxi_route_status"] = "ready"
		if str(flight.get("state", "")) == "route_wait":
			flight["state"] = "taxi_in"
			flight["waypoints"] = pts
			flight["wp_idx"] = 0
	_apply_route_result_to_ui(fallback_result, true, reason, context)

func _on_why_decision_pressed() -> void:
	_play_sfx(sfx_click)
	if f1_proof_label:
		f1_proof_label.text = last_proof_text

func _toggle_defense_panel() -> void:
	_play_sfx(sfx_click)
	if defense_panel:
		defense_panel.visible = not defense_panel.visible
		# O servidor pode ter arrancado depois do jogo: volta a pedir as métricas.
		if defense_panel.visible and not ml_metrics_loaded and backend_client != null:
			backend_client.request_ml_get("/api/ml-metrics")

func _toggle_radar_panel() -> void:
	_play_sfx(sfx_click)
	radar_collapsed = not radar_collapsed
	if left_body_col:
		left_body_col.visible = not radar_collapsed
	if radar_toggle_btn:
		radar_toggle_btn.text = "▶" if radar_collapsed else "◀"
	if left_panel_ref:
		if radar_collapsed:
			left_panel_ref.offset_right = 230
			left_panel_ref.offset_bottom = 128
		else:
			left_panel_ref.offset_right = 342
			left_panel_ref.offset_bottom = 615

func _cycle_speed() -> void:
	_play_sfx(sfx_click)
	if sim_speed == 1.0:
		sim_speed = 2.0
	elif sim_speed == 2.0:
		sim_speed = 4.0
	else:
		sim_speed = 1.0
	speed_button.text = "Vel: %.0fx" % sim_speed

func _cycle_weather() -> void:
	_play_sfx(sfx_click)
	weather_mode = (weather_mode + 1) % 4
	_apply_weather_visuals()

func _apply_weather_visuals() -> void:
	storm_active = (weather_mode == 3)
	if rain_particles:
		rain_particles.emitting = storm_active

	var light_energy := 0.55
	var amber_energy := 0.05
	match weather_mode:
		0:
			weather_button.text = "Clima: Sol"
			sky_mat.sky_top_color = Color(0.22, 0.49, 0.78)
			sky_mat.sky_horizon_color = Color(0.65, 0.80, 0.90)
			sun_light.light_color = Color(1.0, 0.96, 0.90)
			sun_light.light_energy = 0.92
			sun_light.rotation_degrees = Vector3(-44, -36, 0)
			world_env.environment.ambient_light_energy = 0.52
			light_energy = 0.55
			amber_energy = 0.06
			tower_info_labels[0].text = "• Clima: Sol Limpo"
			tower_info_labels[1].text = "• Vento: 18 km/h"
		1:
			weather_button.text = "Clima: Tarde"
			sky_mat.sky_top_color = Color(0.20, 0.22, 0.42)
			sky_mat.sky_horizon_color = Color(0.86, 0.48, 0.30)
			sun_light.light_color = Color(1.0, 0.68, 0.42)
			sun_light.light_energy = 0.82
			sun_light.rotation_degrees = Vector3(-16, -65, 0)
			world_env.environment.ambient_light_energy = 0.45
			light_energy = 1.25
			amber_energy = 0.75
			tower_info_labels[0].text = "• Clima: Entardecer"
			tower_info_labels[1].text = "• Vento: 24 km/h"
		2:
			weather_button.text = "Clima: Noite"
			sky_mat.sky_top_color = Color(0.02, 0.04, 0.10)
			sky_mat.sky_horizon_color = Color(0.06, 0.11, 0.20)
			sun_light.light_color = Color(0.45, 0.60, 0.90)
			sun_light.light_energy = 0.28
			sun_light.rotation_degrees = Vector3(-55, 25, 0)
			world_env.environment.ambient_light_energy = 0.32
			light_energy = 2.0
			amber_energy = 1.85
			tower_info_labels[0].text = "• Clima: Nocturno"
			tower_info_labels[1].text = "• Vento: 14 km/h"
		3:
			weather_button.text = "Clima: Temp."
			sky_mat.sky_top_color = Color(0.06, 0.08, 0.12)
			sky_mat.sky_horizon_color = Color(0.16, 0.20, 0.26)
			sun_light.light_color = Color(0.55, 0.65, 0.78)
			sun_light.light_energy = 0.34
			world_env.environment.ambient_light_energy = 0.36
			light_energy = 2.2
			amber_energy = 1.65
			tower_info_labels[0].text = "• Clima: Tempestade!"
			tower_info_labels[1].text = "• Vento: 52 km/h (R1)"

	for mat in runway_lights:
		mat.emission_energy_multiplier = light_energy
	for mat in taxi_lights:
		mat.emission_energy_multiplier = light_energy
	for mat in terminal_amber_lights:
		mat.emission_energy_multiplier = amber_energy

	if storm_active:
		tower_info_labels[3].text = "• RWY-27R: INTERDITA"
		status_label.text = "R1 Activa: Vento 52 km/h interditou RWY-27R!"
		if game_started:
			_show_toast("TEMPESTADE (Regra R1): RWY-27R interditada!", Color(0.55, 0.14, 0.14, 0.95))
	else:
		tower_info_labels[3].text = "• RWY-27R: Livre"

# ==============================================================================
# LEVELS, FLIGHTS, MOVEMENT & SERVICE VEHICLES
# ==============================================================================

func _start_level(lvl: int) -> void:
	current_level = lvl
	level_ended = false
	ai_mirror_score = 0
	ai_mirror_agent_a_score = 0
	ai_mirror_agent_b_score = 0
	ai_mirror_timer = 0.0
	ai_mirror_elapsed_s = 0.0
	ai_mirror_seed = int(Time.get_ticks_msec() % 2147483647)
	ai_mirror_seed_sent = false
	ai_mirror_error_shown = false
	result_panel.visible = false
	selected_index = -1
	safety = 100
	on_time_count = 0
	delayed_count = 0
	diverted_count = 0
	conflicts_count = 0
	level_elapsed_min = 0.0
	level_start_score = score
	last_flight_delay_min = 0.0
	total_delay_min = 0.0
	for r in runway_times:
		runway_times[r] = 0.0
	for g in gate_times:
		gate_times[g] = 0.0
	for id in aircraft_nodes:
		aircraft_nodes[id].queue_free()
	aircraft_nodes.clear()
	_clear_taxi_route("", true)

	var level_names := {1: "Manhã Calma", 2: "Hora de Ponta", 3: "Tempestade Nocturna", 4: "Gestão Adaptativa"}
	level_label.text = "Nível %d: %s" % [lvl, level_names.get(lvl, "Operação")]

	if lvl == 1:
		weather_mode = 0
	elif lvl == 2:
		weather_mode = 1
	elif lvl == 3:
		weather_mode = 3
	else:
		weather_mode = 2
	_apply_weather_visuals()

	_seed_flights_for_level(lvl)
	_request_mirror_step()
	_spawn_taxiway_obstacles(lvl)
	_process_arrivals()
	_refresh_flight_list()
	_play_sfx(sfx_bong)

func _spawn_taxiway_obstacles(lvl: int) -> void:
	for c in obstacle_container.get_children():
		c.queue_free()
	if lvl == 1:
		blocked_twy_segment = ""
		return
	elif lvl == 2:
		blocked_twy_segment = "center" # Corta a TWY_A entre G3 e G4
	elif lvl == 3:
		blocked_twy_segment = "east"   # Corta a TWY_A entre G6 e a ponta Este
	else:
		blocked_twy_segment = "west"   # Corta a TWY_A entre a ponta Oeste e G1

	# Centro e largura do troco cortado: tem de coincidir com SEGMENT_BLOCKED_EDGES
	# (backend_ai/engines/search_engine/constants.py) e deixar livres as entradas dos portoes.
	var seg_x := 0.0 if blocked_twy_segment == "center" else (37.5 if blocked_twy_segment == "east" else -49.0)
	var seg_w := 6.0 if blocked_twy_segment == "center" else (8.0 if blocked_twy_segment == "east" else 14.0)
	var strip := MeshInstance3D.new()
	var sbox := BoxMesh.new()
	sbox.size = Vector3(seg_w, 0.08, 4.4)
	strip.mesh = sbox
	strip.position = Vector3(seg_x, 0.08, TWY_Z)
	strip.material_override = _material(Color(0.95, 0.22, 0.20), true, 0.3, 1.4)
	obstacle_container.add_child(strip)

	for dx in [-seg_w * 0.5 + 0.5, 0.0, seg_w * 0.5 - 0.5]:
		var cone := _instance_model("res://assets/models/cone.glb")
		if cone:
			cone.position = Vector3(seg_x + dx, 0.95, TWY_Z)
			cone.scale = Vector3(0.0015, 0.0015, 0.0015)
			obstacle_container.add_child(cone)

func _seed_flights_for_level(lvl: int) -> void:
	flights.clear()
	var rng := RandomNumberGenerator.new()
	rng.seed = 100 + lvl * 37
	var count := 7 if lvl == 1 else (11 if lvl == 2 else (14 if lvl == 3 else 16))
	var fuel_min := 16.0 if lvl == 1 else 10.0
	var fuel_max := 26.0 if lvl == 1 else 17.5
	var interval_s := float(INTERVALO_CHEGADAS_S.get(lvl, 6.0))
	if lvl == 4 and not adapted_params.is_empty():
		count = int(adapted_params.get("voos_turno", count))
		var avg_fuel := float(adapted_params.get("combustivel_inicial", 14.0))
		fuel_min = maxf(8.0, avg_fuel - 3.5)
		fuel_max = avg_fuel + 3.5
		interval_s = float(adapted_params.get("intervalo_chegadas_s", interval_s))
		# randf() global: com a seed fixa do nível o sorteio daria sempre o mesmo.
		if randf() < float(adapted_params.get("probabilidade_tempestade", 0.25)):
			weather_mode = 3
			interval_s = maxf(interval_s, INTERVALO_MIN_TEMPESTADE_S)
			_apply_weather_visuals()
	var classes := ["S", "M"] if lvl == 1 else ["S", "S", "M", "L", "L", "M"]
	var prefixes := ["TP", "AZ", "LX", "IB", "AF", "LH"]

	for i in range(count):
		var cls: String = classes[i % classes.size()]
		var prio := "Regular"
		var fuel := rng.randf_range(fuel_min, fuel_max)
		if (lvl >= 2 and i % 5 == 2):
			prio = "Emergência"
			fuel = rng.randf_range(8.5, 12.5)
		elif i % 3 == 1:
			prio = "VIP"
			fuel = rng.randf_range(maxf(9.5, fuel_min), fuel_max)

		flights.append({
			"id": "%s%d" % [prefixes[i % prefixes.size()], 100 + lvl * 50 + i * 7],
			"class": cls,
			"eta": i * interval_s * 0.5,  # minutos do jogo (1 s = 0,5 min)
			"chega_em_s": i * interval_s,
			"fuel": fuel,
			"fuel_inicial": fuel,
			"priority": prio,
			"state": "scheduled",
			"risk": 0.75 if prio == "Emergência" else rng.randf_range(0.18, 0.52)
		})

## Põe no radar os voos cuja hora prevista (eta) já chegou.
func _process_arrivals() -> void:
	var arrived := false
	for i in range(flights.size()):
		var flight: Dictionary = flights[i]
		if flight["state"] != "scheduled" or level_elapsed_min < float(flight["eta"]):
			continue
		arrived = true
		flight["state"] = "radar"
		_spawn_aircraft(flight)
		_request_predict_delay(flight)
		if aircraft_nodes.has(flight["id"]):
			var node: Node3D = aircraft_nodes[flight["id"]]
			var angle: float = float(i) * (TAU / float(maxi(1, flights.size())))
			flight["orbit_angle"] = angle
			flight["orbit_radius"] = 62.0 + (i % 2) * 14.0
			flight["orbit_y"] = 24.0 + float(i % 4) * 2.5
			node.position = Vector3(cos(angle) * flight["orbit_radius"], flight["orbit_y"], sin(angle) * flight["orbit_radius"] * 0.55)
	if arrived:
		_refresh_flight_list()

func _spawn_aircraft(flight: Dictionary) -> void:
	if aircraft_nodes.has(flight["id"]):
		aircraft_nodes[flight["id"]].queue_free()
		aircraft_nodes.erase(flight["id"])

	var model_path := "res://assets/models/propeller_plane.glb"
	var scale_vec := Vector3(0.85, 0.85, 0.85)
	var y_off := 0.05
	if flight["class"] == "M":
		model_path = "res://assets/models/commercial-passenger-airliner-low-poly.glb"
		scale_vec = Vector3(5.0, 5.0, 5.0)
		y_off = 1.75
	elif flight["class"] == "L":
		model_path = "res://assets/models/jumbo-wide-body-airliner-low-poly.glb"
		scale_vec = Vector3(6.2, 6.2, 6.2)
		y_off = 2.08

	flight["y_off"] = y_off

	var wrapper := Node3D.new()
	var model := _instance_model(model_path)
	if model:
		model.scale = scale_vec
		model.rotation_degrees.y = 180.0
		wrapper.add_child(model)
	else:
		wrapper.add_child(_create_fallback_aircraft())

	# Navigation lights (left red, right green, tail white)
	_add_nav_light(wrapper, Vector3(-4.2, 0.4, 0.5), Color(1.0, 0.15, 0.15))
	_add_nav_light(wrapper, Vector3(4.2, 0.4, 0.5), Color(0.15, 1.0, 0.35))
	_add_nav_light(wrapper, Vector3(0.0, 1.6, 4.2), Color(1.0, 1.0, 0.95))

	# Clickable collider for 3D selection
	var body := StaticBody3D.new()
	body.set_meta("flight_id", flight["id"])
	var col := CollisionShape3D.new()
	var sph := SphereShape3D.new()
	sph.radius = 5.5
	col.shape = sph
	body.add_child(col)
	wrapper.add_child(body)

	var badge := Label3D.new()
	badge.name = "Badge"
	badge.text = "%s [%s]" % [flight["id"], flight["class"]]
	badge.position = Vector3(0, 4.8, 0)
	badge.font_size = 28
	badge.outline_size = 6
	badge.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	if flight["priority"] == "Emergência":
		badge.modulate = Color(1.0, 0.35, 0.35)
	elif flight["priority"] == "VIP":
		badge.modulate = Color(1.0, 0.85, 0.30)
	else:
		badge.modulate = Color(0.55, 0.92, 1.0)
	wrapper.add_child(badge)

	add_child(wrapper)
	aircraft_nodes[flight["id"]] = wrapper

func _add_nav_light(parent: Node3D, pos: Vector3, color: Color) -> void:
	var m := MeshInstance3D.new()
	var s := SphereMesh.new()
	s.radius = 0.22
	m.mesh = s
	m.position = pos
	m.material_override = _material(color, true, 0.2, 2.2)
	parent.add_child(m)

func _create_fallback_aircraft() -> Node3D:
	var aircraft := Node3D.new()
	var fuselage := MeshInstance3D.new()
	var fbox := BoxMesh.new()
	fbox.size = Vector3(2, 1.5, 10)
	fuselage.mesh = fbox
	fuselage.material_override = _material(Color(0.85, 0.88, 0.92))
	aircraft.add_child(fuselage)
	return aircraft

func _refresh_flight_list() -> void:
	var prev_sel := selected_index
	flight_list.clear()
	var state_map := {
		"scheduled": "Previsto",
		"radar": "Radar",
		"approaching": "Aprox.",
		"landing_roll": "Pista",
		"taxi_in": "Táxi",
		"route_wait": "Aguarda rota",
		"turnaround": "Portão",
		"taxi_out": "Saída",
		"takeoff": "Descol.",
		"completed": "OK",
		"diverted": "Desviado"
	}
	for i in range(flights.size()):
		var flight: Dictionary = flights[i]
		var st_key: String = str(flight["state"])
		var st: String = state_map.get(st_key, st_key)
		if st_key == "scheduled":
			st = "em %ds" % maxi(0, int(ceilf((float(flight["eta"]) - level_elapsed_min) * 2.0)))
		var fuel_str := "%dm" % maxi(0, int(ceilf(float(flight["fuel"]))))
		var prio_tag := "!" if flight["priority"] == "Emergência" else ("*" if flight["priority"] == "VIP" else "")
		var row_color := _get_flight_state_color(flight)
		var icon := _get_color_dot(row_color)
		flight_list.add_item("%s%s [%s] | %s | %s" % [prio_tag, flight["id"], flight["class"], fuel_str, st], icon)
		flight_list.set_item_custom_fg_color(i, row_color)
	if prev_sel >= 0 and prev_sel < flight_list.item_count:
		flight_list.select(prev_sel)

	_update_ai_score_label()
	safety_label.text = "Segurança: %d%%" % safety
	_update_selected_card()

func _update_ai_score_label() -> void:
	if score_label:
		if demo_mode:
			score_label.text = (
				"Agente A: indisponível"
				if ai_mirror_error_shown
				else "Agente A: %d" % ai_mirror_agent_a_score
			)
		else:
			score_label.text = "Jogador: %d" % score
	if ai_score_label:
		var label := "Agente B" if demo_mode else "IA Rival"
		if ai_mirror_error_shown:
			ai_score_label.text = "%s: indisponível" % label
		else:
			ai_score_label.text = "%s: %d" % [label, ai_mirror_score]

func _get_flight_state_color(flight: Dictionary) -> Color:
	var st: String = str(flight["state"])
	if st == "scheduled":
		return Color(0.55, 0.62, 0.70)
	if st == "radar":
		if flight["priority"] == "Emergência":
			return Color(1.0, 0.34, 0.34)
		if flight["priority"] == "VIP":
			return Color(1.0, 0.82, 0.30)
		return Color(0.45, 0.82, 1.0)
	elif st == "approaching" or st == "landing_roll":
		return Color(1.0, 0.66, 0.24)
	elif st == "taxi_in" or st == "turnaround" or st == "taxi_out":
		return Color(0.32, 0.92, 0.78)
	elif st == "route_wait":
		return Color(1.0, 0.78, 0.30)
	elif st == "takeoff":
		return Color(0.45, 0.96, 0.56)
	elif st == "completed":
		return Color(0.55, 0.74, 0.62)
	return Color(0.82, 0.28, 0.28)

func _get_color_dot(color: Color) -> ImageTexture:
	var key := color.to_html(false)
	if state_icons.has(key):
		return state_icons[key]
	var img := Image.create(12, 12, false, Image.FORMAT_RGBA8)
	img.fill(Color(0, 0, 0, 0))
	for y in range(2, 10):
		for x in range(2, 10):
			img.set_pixel(x, y, color)
	var tex := ImageTexture.create_from_image(img)
	state_icons[key] = tex
	return tex

func _update_selected_card() -> void:
	if not card_title or not card_fuel_bar or not card_compat:
		return
	if selected_index < 0 or selected_index >= flights.size():
		card_title.text = "Nenhum voo selecionado"
		card_fuel_bar.value = 0.0
		card_compat.text = "Clique num avião no radar ou no 3D."
		return
	var f: Dictionary = flights[selected_index]
	var fuel_val := maxf(0.0, float(f["fuel"]))
	var risk_str := "Risco Alto" if float(f["risk"]) >= 0.65 else ("Risco Médio" if float(f["risk"]) >= 0.30 else "Risco Baixo")
	if f.has("atraso_ml"):
		var risco_ml := str(f.get("risco_ml", ""))
		risk_str = "Risco Médio" if risco_ml == "Medio" else "Risco " + risco_ml
		card_title.text = "%s [%s] • %s • %s (~%.1fm)" % [f["id"], f["class"], f["priority"], risk_str, float(f["atraso_ml"])]
	else:
		card_title.text = "%s [%s] • %s • %s" % [f["id"], f["class"], f["priority"], risk_str]
	card_fuel_bar.value = fuel_val
	if f["class"] == "L":
		card_compat.text = "Compatível: RWY-09L  |  Portões G1–G2  |  Fuel: %dm" % int(ceilf(fuel_val))
	elif f["class"] == "M":
		card_compat.text = "Compatível: RWY-09L/27R  |  Portões G1–G4  |  Fuel: %dm" % int(ceilf(fuel_val))
	else:
		card_compat.text = "Compatível: Todas pistas  |  Portões G1–G6  |  Fuel: %dm" % int(ceilf(fuel_val))

func _on_flight_selected(index: int) -> void:
	_play_sfx(sfx_click)
	selected_index = index
	var flight: Dictionary = flights[index]
	status_label.text = "%s (%s) | Combustível: %d min | %s" % [flight["id"], flight["class"], int(ceilf(float(flight["fuel"]))), flight["priority"]]
	_update_selected_card()
	_request_predict_delay(flight)
	_request_taxi_route_preview()
	if tutorial_active and tutorial_step == 1:
		_set_tutorial_step(2)

func _assign_selected_flight() -> void:
	if selected_index < 0 or selected_index >= flights.size():
		_play_sfx(sfx_error)
		status_label.text = "Selecione primeiro um voo."
		return
	var flight: Dictionary = flights[selected_index]
	var runway := "09L" if runway_option.selected == 0 else "27R"
	var gate := "G%d" % (gate_option.selected + 1)
	_try_assign_flight(flight, runway, gate)

func _auto_assign_next_flight() -> void:
	# Prioritize Emergency, then lowest fuel
	var best_idx := -1
	var best_score := 9999.0
	for i in range(flights.size()):
		var f: Dictionary = flights[i]
		if f["state"] != "radar":
			continue
		var urgency := float(f["fuel"]) - (25.0 if f["priority"] == "Emergência" else (8.0 if f["priority"] == "VIP" else 0.0))
		if urgency < best_score:
			best_score = urgency
			best_idx = i

	if best_idx < 0:
		status_label.text = "Nenhum voo em espera no radar."
		return

	var flight: Dictionary = flights[best_idx]
	var rwy := "09L"
	if flight["class"] != "L" and not storm_active and runway_times["09L"] > 0.0 and runway_times["27R"] <= 0.0:
		rwy = "27R"
	if runway_times[rwy] > 0.0:
		_play_sfx(sfx_error)
		status_label.text = "Aguarde pista %s libertar." % rwy
		return

	var chosen_gate := ""
	var max_gate := 1 if flight["class"] == "L" else (3 if flight["class"] == "M" else 5)
	for g_idx in range(max_gate + 1):
		var g_name := "G%d" % (g_idx + 1)
		if gate_times[g_name] <= 0.0:
			chosen_gate = g_name
			break
	if chosen_gate == "":
		_play_sfx(sfx_error)
		status_label.text = "Todos os portões compatíveis estão ocupados."
		return
	_try_assign_flight(flight, rwy, chosen_gate)

func _try_assign_flight(flight: Dictionary, runway: String, gate: String) -> void:
	if flight["state"] == "scheduled":
		_play_sfx(sfx_error)
		status_label.text = "%s ainda não chegou ao radar." % flight["id"]
		return
	if flight["state"] != "radar":
		_play_sfx(sfx_error)
		status_label.text = "%s já está em operação." % flight["id"]
		return

	var gate_idx := int(gate.substr(1, 1)) - 1
	if logic_enforce_r1 and storm_active and runway == "27R":
		_register_conflict("Bloqueado (R1): RWY-27R interdita pela tempestade!", 10)
		return
	if csp_enforce_class and flight["class"] == "L" and runway != "09L":
		_register_conflict("Inválido (R4): classe L exige RWY-09L.", 10)
		return
	if csp_enforce_separation and runway_times[runway] > 0.0:
		_register_conflict("Pista %s ocupada. Aguarde ou mude." % runway, 5)
		return
	if csp_enforce_separation and gate_times[gate] > 0.0:
		_register_conflict("Portão %s ocupado. Escolha outro." % gate, 5)
		return
	if csp_enforce_class and flight["class"] == "L" and gate_idx > 1:
		_register_conflict("Inválido: classe L exige G1 ou G2.", 10)
		return
	if csp_enforce_class and flight["class"] == "M" and gate_idx > 3:
		_register_conflict("Inválido: classe M exige G1 a G4.", 10)
		return

	var ml_line := ""
	if flight.has("atraso_ml"):
		var facs: Array = flight.get("ml_factores", [])
		ml_line = "\n4. ML: Risco %s (~%.1f min) | %s" % [
			str(flight.get("risco_ml", "N/A")),
			float(flight.get("atraso_ml", 0.0)),
			", ".join(facs.slice(0, 3)) if facs.size() > 0 else "sem factores"
		]
	last_proof_text = "Voo %s [%s | %s | Fuel=%dm]:\n1. Regras: %s\n2. CSP: Alocado a %s / %s (sem conflito)\n3. Pesquisa (%s, w=%.1f): Rota -> %s%s" % [
		flight["id"], flight["class"], flight["priority"], int(ceilf(float(flight["fuel"]))),
		"R1 activa (RWY-27R bloqueada)" if storm_active else "Pistas normais",
		runway, gate, search_algo, search_weight, gate, ml_line
	]
	if f1_proof_label:
		f1_proof_label.text = last_proof_text

	var rwy_z: float = RUNWAY_Z[runway]
	var gx: float = GATE_X[gate_idx]
	var y_off: float = float(flight.get("y_off", 1.0))

	flight["state"] = "approaching"
	flight["runway"] = runway
	flight["gate"] = gate
	flight["gate_idx"] = gate_idx
	var delay_min := maxf(0.0, level_elapsed_min - float(flight.get("eta", 0.0)))
	flight["delay_min"] = delay_min
	last_flight_delay_min = delay_min
	total_delay_min += delay_min
	flight["waypoints"] = [
		Vector3(-125.0, 24.0, rwy_z),
		Vector3(-75.0, y_off, rwy_z)
	]
	flight["wp_idx"] = 0
	flight["turnaround_timer"] = 0.0
	runway_times[runway] = 7.5 if storm_active else 5.5
	gate_times[gate] = 26.0
	score += 100
	_play_sfx(sfx_confirm)
	status_label.text = "%s autorizado: %s -> %s" % [flight["id"], runway, gate]

	if aircraft_nodes.has(flight["id"]):
		aircraft_nodes[flight["id"]].position = Vector3(-135.0, 28.0, rwy_z)

	if backend_client == null:
		var preview_pts := _compute_taxi_waypoints(rwy_z, gx, 0.14)
		_draw_taxi_route(preview_pts)
	else:
		_request_taxi_route_for_assignment(flight, runway, gate)
	_refresh_flight_list()
	if tutorial_active and tutorial_step == 3:
		_set_tutorial_step(4)

func _register_conflict(msg: String, penalty: int) -> void:
	_play_sfx(sfx_error)
	conflicts_count += 1
	safety = max(0, safety - penalty)
	score -= 50
	status_label.text = msg
	_show_toast(msg, Color(0.55, 0.14, 0.14, 0.95))
	_refresh_flight_list()

func _update_visual_flights(dt: float) -> void:
	var list_dirty := false
	fuel_ui_timer += dt
	var refresh_fuel_ui := fuel_ui_timer >= 1.2
	if refresh_fuel_ui:
		fuel_ui_timer = 0.0

	for flight in flights:
		var id: String = flight["id"]
		if not aircraft_nodes.has(id):
			continue
		var node: Node3D = aircraft_nodes[id]
		var st: String = flight["state"]
		var y_off: float = float(flight.get("y_off", 1.0))

		if st == "radar":
			flight["fuel"] = float(flight["fuel"]) - dt * 0.32
			if float(flight["fuel"]) <= 0.0:
				flight["state"] = "diverted"
				diverted_count += 1
				safety = max(0, safety - 25)
				score -= 80
				_play_sfx(sfx_error)
				status_label.text = "ALERTA: %s desviado por falta de combustível!" % id
				node.queue_free()
				aircraft_nodes.erase(id)
				list_dirty = true
				continue

			var angle: float = float(flight.get("orbit_angle", 0.0)) + dt * 0.28
			flight["orbit_angle"] = angle
			var rad: float = float(flight.get("orbit_radius", 65.0))
			var oy: float = float(flight.get("orbit_y", 26.0))
			var next_pos := Vector3(cos(angle) * rad, oy, sin(angle) * rad * 0.55)
			var dir := next_pos - node.position
			if dir.length() > 0.01:
				var target_yaw := atan2(-dir.x, -dir.z)
				node.rotation.y = lerp_angle(node.rotation.y, target_yaw, minf(1.0, dt * 4.0))
				node.rotation.z = lerpf(node.rotation.z, 0.22, minf(1.0, dt * 2.0))
			node.position = next_pos
			var badge_r: Label3D = node.get_node_or_null("Badge")
			if badge_r:
				badge_r.text = "%s [%s] %dm" % [id, flight["class"], maxi(0, int(ceilf(float(flight["fuel"]))))]
			continue

		if st == "turnaround":
			flight["turnaround_timer"] = float(flight["turnaround_timer"]) - dt
			if flight["turnaround_timer"] <= 0.0:
				var gx: float = GATE_X[int(flight["gate_idx"])]
				var rwy_z: float = RUNWAY_Z[flight["runway"]]
				flight["state"] = "taxi_out"
				var out_pts: Array = flight.get("departure_pts", [])
				if out_pts.is_empty():
					out_pts = _compute_departure_waypoints(rwy_z, gx, y_off)
				flight["waypoints"] = out_pts
				flight["wp_idx"] = 0
				_draw_taxi_route(
					out_pts, str(flight.get("taxi_route_algorithm", search_algo)), id, 0, 0, node.position, true, true
				)
				list_dirty = true
			continue

		if st == "route_wait":
			continue

		if st == "completed" or st == "diverted":
			continue

		var wps: Array = flight.get("waypoints", [])
		var idx: int = int(flight.get("wp_idx", 0))
		if idx >= wps.size():
			continue

		var target: Vector3 = wps[idx]
		var speed := 14.0
		if st == "approaching":
			speed = 32.0
		elif st == "landing_roll":
			speed = 26.0
		elif st == "takeoff":
			speed = 34.0 if idx == 0 else 44.0

		var to_target := target - node.position
		var dist := to_target.length()
		if dist < 1.2:
			node.position = target
			idx += 1
			flight["wp_idx"] = idx
			if idx >= wps.size():
				list_dirty = _advance_flight_phase(flight, node.position) or list_dirty
		else:
			var dir := to_target / dist
			node.position += dir * minf(dist, speed * dt)
			var flat_dir := Vector3(dir.x, 0, dir.z)
			if flat_dir.length() > 0.01:
				var target_yaw := atan2(-flat_dir.x, -flat_dir.z)
				node.rotation.y = lerp_angle(node.rotation.y, target_yaw, minf(1.0, dt * 5.0))
			var target_pitch := 0.0
			if st == "approaching":
				target_pitch = -0.12
			elif st == "takeoff" and idx > 0:
				target_pitch = 0.22
			node.rotation.x = lerpf(node.rotation.x, target_pitch, minf(1.0, dt * 4.0))
			node.rotation.z = lerpf(node.rotation.z, 0.0, minf(1.0, dt * 4.0))

		var route_key := "flight:" + id
		var route_state: Dictionary = _route_visual_states.get(route_key, {})
		if (
			(st == "taxi_in" or st == "taxi_out")
			and idx < wps.size()
			and str(flight.get("taxi_route_status", "")) == "ready"
			and bool(route_state.get("dashed", false))
		):
			var current_segment := idx - 1
			_draw_taxi_route(
				wps,
				str(flight.get("taxi_route_algorithm", search_algo)),
				id,
				maxi(0, current_segment),
				current_segment,
				node.position,
				true,
				true
			)

		var badge: Label3D = node.get_node_or_null("Badge")
		if badge:
			badge.text = "%s [%s]" % [id, flight["class"]]

	if list_dirty or refresh_fuel_ui:
		_refresh_flight_list()

func _advance_flight_phase(flight: Dictionary, pos: Vector3) -> bool:
	var st: String = flight["state"]
	var y_off: float = float(flight.get("y_off", 1.0))
	var rwy_z: float = RUNWAY_Z[flight["runway"]]
	var gx: float = GATE_X[int(flight["gate_idx"])]

	match st:
		"approaching":
			_spawn_touchdown_smoke(pos)
			flight["state"] = "landing_roll"
			flight["waypoints"] = [Vector3(45.0, y_off, rwy_z)]
			flight["wp_idx"] = 0
		"landing_roll":
			if flight.has("backend_taxi_pts") and flight["backend_taxi_pts"].size() > 0:
				flight["state"] = "taxi_in"
				flight["waypoints"] = flight["backend_taxi_pts"]
				flight["wp_idx"] = 0
			elif str(flight.get("taxi_route_status", "")) == "pending":
				flight["state"] = "route_wait"
				flight["waypoints"] = []
				flight["wp_idx"] = 0
				status_label.text = "%s aguarda a rota do motor Python." % flight["id"]
			elif str(flight.get("taxi_route_status", "")) == "failed":
				flight["state"] = "route_wait"
				flight["waypoints"] = []
				flight["wp_idx"] = 0
				status_label.text = "Sem rota para %s; avião aguarda na pista." % flight["id"]
			else:
				flight["state"] = "taxi_in"
				flight["waypoints"] = _compute_taxi_waypoints(rwy_z, gx, y_off)
				flight["wp_idx"] = 0
		"taxi_in":
			_clear_taxi_route(str(flight.get("id", "")))
			flight["state"] = "turnaround"
			flight["turnaround_timer"] = 5.0
			_dispatch_service_vehicles(gx, GATE_Z)
			_request_departure_route(flight)
		"taxi_out":
			_clear_taxi_route(str(flight.get("id", "")))
			flight["state"] = "takeoff"
			flight["waypoints"] = [
				Vector3(55.0, y_off, rwy_z),
				Vector3(135.0, 30.0, rwy_z)
			]
			flight["wp_idx"] = 0
		"takeoff":
			flight["state"] = "completed"
			var f_delay := float(flight.get("delay_min", 0.0))
			if f_delay <= 5.0:
				on_time_count += 1
				score += 50
			else:
				delayed_count += 1
				score = maxi(0, score - int(f_delay) * 2)
			_play_sfx(sfx_confirm)
			status_label.text = "%s descolou! (Atraso: %.1f min)" % [flight["id"], f_delay]
			var id: String = flight["id"]
			if aircraft_nodes.has(id):
				aircraft_nodes[id].queue_free()
				aircraft_nodes.erase(id)
	return true

func _dispatch_service_vehicles(gx: float, gz: float) -> void:
	var configs := [
		{"path": "res://assets/models/fuel_truck.glb", "dx": 4.5, "dz": 1.0},
		{"path": "res://assets/models/baggage_tug.glb", "dx": -4.2, "dz": 1.5},
	]
	for cfg in configs:
		var truck := _instance_model(cfg["path"])
		if not truck:
			continue
		var start_pos := Vector3(gx + float(cfg["dx"]), 0.05, -22.0)
		var target_pos := Vector3(gx + float(cfg["dx"]), 0.05, gz + float(cfg["dz"]))
		truck.position = start_pos
		truck.scale = Vector3(1.1, 1.1, 1.1)
		add_child(truck)
		vehicle_agents.append({
			"node": truck,
			"start": start_pos,
			"target": target_pos,
			"phase": 0,
			"timer": 2.5
		})

func _update_vehicles(dt: float) -> void:
	for i in range(vehicle_agents.size() - 1, -1, -1):
		var v: Dictionary = vehicle_agents[i]
		var node: Node3D = v["node"]
		var phase: int = v["phase"]
		if phase == 0:
			var to_t: Vector3 = v["target"] - node.position
			if to_t.length() < 0.5:
				v["phase"] = 1
			else:
				# Virar antes de mover: o ultimo passo pode cair exactamente no destino.
				node.look_at(v["target"], Vector3.UP)
				node.position += to_t.normalized() * minf(to_t.length(), 11.0 * dt)
		elif phase == 1:
			v["timer"] = float(v["timer"]) - dt
			if v["timer"] <= 0.0:
				v["phase"] = 2
		elif phase == 2:
			var to_s: Vector3 = v["start"] - node.position
			if to_s.length() < 0.5:
				node.queue_free()
				vehicle_agents.remove_at(i)
			else:
				# Virar antes de mover: o ultimo passo pode cair exactamente no destino.
				node.look_at(v["start"], Vector3.UP)
				node.position += to_s.normalized() * minf(to_s.length(), 11.0 * dt)

func _compute_taxi_waypoints(rwy_z: float, gx: float, y_val: float) -> Array:
	var needs_detour := false
	if blocked_twy_segment == "center" and gx < 12.0:
		needs_detour = true
	elif blocked_twy_segment == "east" and gx < 45.0:
		needs_detour = true
	elif blocked_twy_segment == "west" and gx < -24.0:
		needs_detour = true
	if search_algo == "DFS":
		needs_detour = true

	if needs_detour:
		# Com o centro cortado (entre G3 e G4), o G3 so tem acesso pela travessa Oeste.
		var cross_x := -24.0 if gx <= -18.0 or (blocked_twy_segment == "center" and gx < 0.0) else 12.0
		return [
			Vector3(45.0, y_val, rwy_z),
			Vector3(45.0, y_val, TWY_B_Z),
			Vector3(cross_x, y_val, TWY_B_Z),
			Vector3(cross_x, y_val, TWY_Z),
			Vector3(gx, y_val, TWY_Z),
			Vector3(gx, y_val, GATE_Z)
		]
	return [
		Vector3(45.0, y_val, rwy_z),
		Vector3(45.0, y_val, TWY_Z),
		Vector3(gx, y_val, TWY_Z),
		Vector3(gx, y_val, GATE_Z)
	]

func _compute_departure_waypoints(rwy_z: float, gx: float, y_val: float) -> Array:
	# Reserva local da saida (portao -> cabeceira Oeste), usada sem resposta do Python.
	var pts: Array = [Vector3(gx, y_val, GATE_Z), Vector3(gx, y_val, TWY_Z)]
	var cross_x := -68.0
	if blocked_twy_segment == "west":
		cross_x = -24.0
	elif blocked_twy_segment == "center" and gx > 0.0:
		cross_x = 12.0
	pts.append(Vector3(cross_x, y_val, TWY_Z))
	if cross_x != -68.0:
		pts.append(Vector3(cross_x, y_val, TWY_B_Z))
		pts.append(Vector3(-68.0, y_val, TWY_B_Z))
	pts.append(Vector3(-68.0, y_val, rwy_z))
	return pts

func _get_algo_color(algo: String) -> Color:
	var a := algo.to_lower()
	if "dijkstra" in a:
		return Color(0.30, 0.65, 1.0)
	elif "greedy" in a:
		return Color(1.0, 0.78, 0.22)
	elif "bfs" in a:
		return Color(0.76, 0.46, 1.0)
	elif "dfs" in a:
		return Color(1.0, 0.42, 0.30)
	return Color(0.20, 0.95, 0.78)

func _flight_has_ready_taxi_route(flight_id: String) -> bool:
	if flight_id == "":
		return false
	for flight in flights:
		if str(flight.get("id", "")) == flight_id:
			return str(flight.get("state", "")) in ["taxi_in", "taxi_out"] and str(flight.get("taxi_route_status", "")) == "ready"
	return false

func _mark_taxi_routes_dashed() -> void:
	for route_key in _route_visual_states.keys():
		var state: Dictionary = _route_visual_states[route_key]
		var flight_id := str(state.get("flight_id", ""))
		_draw_taxi_route(
			state.get("points", []),
			str(state.get("algorithm", search_algo)),
			flight_id,
			int(state.get("completed_segments", 0)),
			int(state.get("current_segment", -1)),
			state.get("current_position", Vector3.ZERO),
			true,
			_flight_has_ready_taxi_route(flight_id)
		)

func _draw_taxi_route(
	pts: Array,
	algorithm: String = "",
	flight_id: String = "",
	completed_segments: int = 0,
	current_segment: int = -1,
	current_position: Vector3 = Vector3.ZERO,
	dashed: bool = false,
	remove_passed: bool = false
) -> void:
	var route_algorithm := algorithm if algorithm != "" else search_algo
	var route_key := "flight:" + flight_id if flight_id != "" else "preview"
	var dash_length := 1.4
	var dash_gap := 0.9
	var progress_bucket := -1
	if current_segment >= 0 and current_segment < pts.size() - 1:
		progress_bucket = int(pts[current_segment].distance_to(current_position) / (dash_length + dash_gap))
	var signature := "%s|%s|%d|%d|%d|%s|%s" % [
		route_algorithm, str(pts), completed_segments, current_segment, progress_bucket,
		str(dashed), str(remove_passed)
	]
	if str(_route_visual_signatures.get(route_key, "")) == signature:
		return
	var group: Node3D = _route_visual_nodes.get(route_key)
	if group == null:
		group = Node3D.new()
		group.name = "Route_" + route_key.replace(":", "_")
		route_container.add_child(group)
		_route_visual_nodes[route_key] = group
	else:
		for child in group.get_children():
			group.remove_child(child)
			child.queue_free()
	_route_visual_signatures[route_key] = signature
	_route_visual_states[route_key] = {
		"points": pts.duplicate(),
		"algorithm": route_algorithm,
		"flight_id": flight_id,
		"completed_segments": completed_segments,
		"current_segment": current_segment,
		"current_position": current_position,
		"dashed": dashed,
		"remove_passed": remove_passed
	}
	var col := _get_algo_color(route_algorithm)
	var mat := _material(col, true, 0.2, 1.8)
	for i in range(pts.size()):
		if dashed and remove_passed and i <= current_segment:
			continue
		var node_dot := MeshInstance3D.new()
		var sph := SphereMesh.new()
		sph.radius = 0.42
		node_dot.mesh = sph
		node_dot.position = pts[i] + Vector3(0, 0.08, 0)
		node_dot.material_override = mat
		group.add_child(node_dot)
	for i in range(pts.size() - 1):
		var a: Vector3 = pts[i]
		var b: Vector3 = pts[i + 1]
		if not dashed:
			_add_taxi_route_segment(group, a, b, mat)
		elif remove_passed and i < completed_segments:
			continue
		elif remove_passed and i == current_segment:
			var segment := b - a
			var trail_start := a
			if segment.length_squared() > 0.0001:
				var progress := clampf((current_position - a).dot(segment) / segment.length_squared(), 0.0, 1.0)
				trail_start = a.lerp(b, progress)
			if trail_start.distance_to(b) > 0.01:
				_add_taxi_route_dashes(group, trail_start, b, mat, dash_length, dash_gap)
		else:
			_add_taxi_route_dashes(group, a, b, mat, dash_length, dash_gap)

func _add_taxi_route_dashes(
	parent: Node3D,
	a: Vector3,
	b: Vector3,
	mat: StandardMaterial3D,
	dash_length: float,
	dash_gap: float
) -> void:
	var length := a.distance_to(b)
	if length <= 0.01:
		return
	var direction := (b - a).normalized()
	var offset := 0.0
	while offset < length:
		var piece_length := minf(dash_length, length - offset)
		var piece_start := a + direction * offset
		var piece_end := piece_start + direction * piece_length
		_add_taxi_route_segment(parent, piece_start, piece_end, mat)
		offset += dash_length + dash_gap

func _add_taxi_route_segment(parent: Node3D, a: Vector3, b: Vector3, mat: StandardMaterial3D) -> void:
	var length := a.distance_to(b)
	if length <= 0.01:
		return # Pedaco invisivel e sem direccao definida.
	var seg := MeshInstance3D.new()
	var box := BoxMesh.new()
	box.size = Vector3(0.45, 0.05, length)
	seg.mesh = box
	seg.position = (a + b) * 0.5
	seg.look_at_from_position(seg.position, b, Vector3.UP)
	seg.material_override = mat
	parent.add_child(seg)

func _clear_taxi_route(flight_id: String = "", clear_all: bool = false) -> void:
	if route_container == null:
		return
	if clear_all:
		for child in route_container.get_children():
			route_container.remove_child(child)
			child.queue_free()
		_route_visual_nodes.clear()
		_route_visual_signatures.clear()
		_route_visual_states.clear()
		return
	var route_key := "flight:" + flight_id if flight_id != "" else "preview"
	var group: Node3D = _route_visual_nodes.get(route_key)
	if group != null:
		_route_visual_nodes.erase(route_key)
		_route_visual_signatures.erase(route_key)
		_route_visual_states.erase(route_key)
		route_container.remove_child(group)
		group.queue_free()

func _update_gate_markers() -> void:
	var sel_cls := ""
	if selected_index >= 0 and selected_index < flights.size():
		if flights[selected_index]["state"] == "radar":
			sel_cls = flights[selected_index]["class"]

	for i in range(6):
		var gate_id := "G%d" % (i + 1)
		var mat: StandardMaterial3D = gate_markers[gate_id]
		var incompatible := (sel_cls == "L" and i > 1) or (sel_cls == "M" and i > 3)
		if incompatible:
			mat.albedo_color = Color(0.95, 0.22, 0.22)
			mat.emission = Color(0.95, 0.22, 0.22)
		elif gate_times.get(gate_id, 0.0) > 0.0:
			mat.albedo_color = Color(1.0, 0.65, 0.18)
			mat.emission = Color(1.0, 0.65, 0.18)
		else:
			mat.albedo_color = Color(0.20, 0.92, 0.52)
			mat.emission = Color(0.20, 0.92, 0.52)

func _check_level_end() -> void:
	if safety <= 0 or diverted_count >= 3:
		_show_level_result(false)
		return
	var active := 0
	for f in flights:
		if f["state"] != "completed" and f["state"] != "diverted":
			active += 1
	if active == 0 and flights.size() > 0:
		score += 200 if (conflicts_count == 0 and diverted_count == 0) else 0
		_show_level_result(true)

func _show_level_result(victory: bool) -> void:
	level_ended = true
	result_panel.visible = true
	if victory:
		_play_sfx(sfx_bong)
		result_title.text = "NÍVEL %d CONCLUÍDO!" % current_level
		result_title.add_theme_color_override("font_color", Color(0.45, 0.95, 0.65))
		result_btn.text = "Próximo Nível" if current_level < 4 else "Jogar Novamente"
	else:
		_play_sfx(sfx_error)
		result_title.text = "TURNO FALHADO"
		result_title.add_theme_color_override("font_color", Color(1.0, 0.35, 0.35))
		result_btn.text = "Tentar Novamente"

	var total_f := maxi(1, on_time_count + delayed_count + diverted_count)
	var punctuality := float(on_time_count) / float(total_f)
	result_body.text = "Pontuação: %d  |  Segurança: %d%%  |  Pontualidade: %.0f%%\nPontuais: %d  |  Atrasados: %d  |  Desviados: %d\nConflitos: %d  |  Atraso total: %.1f min" % [
		score, safety, punctuality * 100.0, on_time_count, delayed_count, diverted_count, conflicts_count, total_delay_min
	]
	if backend_client != null:  # também nas derrotas: é quem mais precisa de adaptação
		# O placar da IA recomeça em cada nível; o do jogador acumula.
		var score_delta := score - level_start_score - ai_mirror_agent_a_score
		if demo_mode:
			score_delta = ai_mirror_agent_a_score - ai_mirror_agent_b_score
		backend_client.request_ml("/api/adapt-difficulty", {
			"pontualidade": punctuality,
			"conflitos": conflicts_count,
			"score_delta": score_delta,
			"nivel_actual": current_level
		})

func _request_predict_delay(flight: Dictionary) -> void:
	if backend_client == null:
		return
	var rwy_occ := 0
	for r in runway_times:
		if runway_times[r] > 0.0:
			rwy_occ += 1
	var gate_occ := 0
	for g in gate_times:
		if gate_times[g] > 0.0:
			gate_occ += 1
	var hora := (int(simulated_minutes) / 60) % 24
	var wind := 52.0 if storm_active else (24.0 if weather_mode == 1 else (14.0 if weather_mode == 2 else 18.0))
	backend_client.request_ml("/api/predict-delay", {
		"hora_dia": hora,
		"classe_aeronave": flight["class"],
		"codigo_clima": weather_mode,
		"vento_kmh": wind,
		"ocupacao_pistas": rwy_occ,
		"ocupacao_portoes": gate_occ,
		"atraso_voo_anterior": minf(60.0, last_flight_delay_min),
		"flight_id": flight["id"]
	})

func _request_mirror_step() -> void:
	if backend_client == null:
		ai_mirror_error_shown = true
		_update_ai_score_label()
		return
	if ai_mirror_elapsed_s < 1.0 and ai_mirror_seed_sent:
		return
	var new_flights: Array = []
	if not ai_mirror_seed_sent:
		for flight in flights:
			new_flights.append({
				"id": str(flight.get("id", "")),
				"class": str(flight.get("class", "S")),
				"priority": str(flight.get("priority", "Regular")),
				"fuel": float(flight.get("fuel_inicial", 20.0)),
				"chega_em_s": float(flight.get("chega_em_s", 0.0))
			})
	var wind := 52.0 if storm_active else (24.0 if weather_mode == 1 else (14.0 if weather_mode == 2 else 18.0))
	var payload := {
		"tick": int(floor(ai_mirror_elapsed_s)),
		"seed": ai_mirror_seed,
		"new_flights": new_flights,
		"weather": weather_mode,
		"wind_kmh": wind,
		"storm_active": storm_active,
		"demo_mode": demo_mode,
		"level": current_level,
		"player_score": score
	}
	if backend_client.request_mirror_step(payload):
		ai_mirror_seed_sent = true

func _on_backend_ml_ready(endpoint: String, result: Dictionary) -> void:
	if endpoint == "/api/ml-metrics":
		ml_metrics_loaded = true
		if f1_ml_label:
			var clf: Dictionary = result.get("classificacao", {})
			var reg: Dictionary = result.get("regressao", {})
			var dados: Dictionary = result.get("dados", {})
			f1_ml_label.text = (
				"Classificador: DecisionTreeClassifier\n" +
				"  Accuracy: %.1f%% | F1: %.1f%%\n" +
				"Regressão: RandomForestRegressor\n" +
				"  MAE: %.2f min | R²: %.2f\n" +
				"Dataset: %d amostras (%d treino / %d teste)\n" +
				"Estado: Ligado ao backend Python!"
			) % [
				float(clf.get("accuracy", 0.0)) * 100.0,
				float(clf.get("f1_score", 0.0)) * 100.0,
				float(reg.get("mae", 0.0)),
				float(reg.get("r2", 0.0)),
				int(dados.get("total", 0)),
				int(dados.get("treino", 0)),
				int(dados.get("teste", 0)),
			]
	elif endpoint == "/api/predict-delay":
		var fid := str(result.get("flight_id", ""))
		for f in flights:
			if f["id"] == fid:
				f["risk"] = float(result.get("probabilidade_atraso", f["risk"]))
				f["risco_ml"] = str(result.get("risco", ""))
				f["atraso_ml"] = float(result.get("atraso_estimado_min", 0.0))
				f["ml_factores"] = result.get("fatores_principais", [])
				break
		_update_selected_card()
	elif endpoint == "/api/adapt-difficulty":
		adapted_params = result
		var perfil := str(result.get("perfil", "Intermédio"))
		var just := str(result.get("justificacao", ""))
		_show_toast("Adaptação ML: Perfil %s — %s" % [perfil, just], Color(0.14, 0.36, 0.56, 0.95))

func _on_backend_mirror_ready(result: Dictionary) -> void:
	if int(result.get("seed", -1)) != ai_mirror_seed:
		return
	var agent_a: Dictionary = result.get("agente_a", {})
	var agent_b: Dictionary = result.get("agente_b", {})
	ai_mirror_agent_a_score = int(agent_a.get("score", ai_mirror_agent_a_score))
	ai_mirror_agent_b_score = int(agent_b.get("score", ai_mirror_agent_b_score))
	ai_mirror_score = ai_mirror_agent_b_score if demo_mode else ai_mirror_agent_a_score
	ai_mirror_error_shown = false
	_update_ai_score_label()

func _on_backend_mirror_failed(reason: String, payload: Dictionary) -> void:
	if int(payload.get("seed", -1)) != ai_mirror_seed:
		return
	ai_mirror_seed_sent = false
	if ai_mirror_error_shown:
		return
	ai_mirror_error_shown = true
	_update_ai_score_label()
	_show_toast("IA rival indisponível: %s" % reason, Color(0.55, 0.14, 0.14, 0.94))

func _on_backend_ml_failed(endpoint: String, reason: String, _payload: Dictionary) -> void:
	if endpoint == "/api/ml-metrics" and f1_ml_label:
		f1_ml_label.text = "Servidor de IA desligado (%s).\nArranca-o e volta a abrir este painel com F1." % reason

func _on_result_button_pressed() -> void:
	_play_sfx(sfx_click)
	if result_title.text == "TURNO FALHADO":
		_start_level(current_level)
	elif current_level < 4:
		_start_level(current_level + 1)
	else:
		score = 0
		_start_level(1)

# ==============================================================================
# HELPERS
# ==============================================================================

func _instance_model(path: String) -> Node3D:
	if not ResourceLoader.exists(path):
		return null
	var scene := load(path) as PackedScene
	if scene:
		return scene.instantiate() as Node3D
	return null

func _material(color: Color, emissive: bool = false, roughness: float = 0.8, emission_energy: float = 0.75) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.albedo_color = color
	material.roughness = roughness
	if emissive:
		material.emission_enabled = true
		material.emission = color
		material.emission_energy_multiplier = emission_energy
	return material
