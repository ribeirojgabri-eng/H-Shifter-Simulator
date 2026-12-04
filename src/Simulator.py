import pygame
import sys
import math
import time

# # --- System Initialization ---
pygame.init()
WIDTH, HEIGHT = 1024, 768
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Concept S - Full Powertrain & H-Shifter Simulator")

# Colors (Optimized Palette)
COLOR_BG = (15, 15, 15)
COLOR_PANEL = (30, 30, 30)
COLOR_TEXT = (240, 240, 240)
COLOR_TEXT_MUTED = (150, 150, 150)
COLOR_GEAR_ACTIVE = (0, 255, 100)
COLOR_SHIFTER_LINE = (80, 80, 80)
COLOR_NEEDLE = (255, 50, 50)
COLOR_ALERT = (255, 180, 0)

# Fonts
font_large = pygame.font.SysFont("Consolas", 36, bold=True)
font_medium = pygame.font.SysFont("Arial", 22, bold=True)
font_small = pygame.font.SysFont("Arial", 16)

# --- 1. PHYSICS AND DYNAMICS PARAMETERS ---
MASSA_CARRO = 1240.0         # kg
RAIO_PNEU = 0.32              # meters (wheel radius)
FINAL_DRIVE = 3.27            # Final drive ratio
RPM_MAX = 6500.0
RPM_IDLE = 900.0
RPM_STALL = 650.0
ACCEL_RPM_SEC = 4500.0
DECEL_RPM_SEC = 2500.0

RELACOES_MARCHA = {
    'N': 0.0,
    '1': 3.83, '2': 2.36, '3': 1.55,
    '4': 1.16, '5': 0.92, '6': 0.75, 'R': -3.50
}

C_AERODINAMICO = 0.35 * 2.1 * 1.225 / 2.0
C_ROLAMENTO = 0.015 * MASSA_CARRO * 9.81

# Initial powertrain states
car_velocity = 0.0            # m/s (Positive = Forward, Negative = Reverse)
engine_rpm = RPM_IDLE
marcha_atual = 'N'
motor_ligado = True
clutch_engagement = 1.0       # 1.0 = Engaged, 0.0 = Disengaged
CLUTCH_ENGAGE_SPEED = 5.0
CLUTCH_DISENGAGE_SPEED = 15.0

# --- 2. H-Shifter Layout Configuration
cx, cy = 780, 450
dist_x, dist_y = 60, 70
layout_marchas = {
    '1': (cx - dist_x, cy - dist_y),
    '3': (cx, cy - dist_y),
    '5': (cx + dist_x, cy - dist_y),
    'R': (cx - (dist_x * 2), cy + dist_y),
    '2': (cx - dist_x, cy + dist_y),
    '4': (cx, cy + dist_y),
    '6': (cx + dist_x, cy + dist_y)
}
shifter_pos_travada = (cx, cy)
RAIO_ENGATE = 35

# Input states
acelerador_pressionado = False
ctrl_pressionado = False
mouse_pos = (cx, cy)

# --- 3. Physics Utility Functions
def encontrar_marcha_mais_proxima(pos_mouse):
    menor_distancia = float('inf')
    marcha_perto = 'N'
    for nome, pos in layout_marchas.items():
        dist = math.hypot(pos_mouse[0] - pos[0], pos_mouse[1] - pos[1])
        if dist < menor_distancia:
            menor_distancia = dist
            marcha_perto = nome
    if menor_distancia > RAIO_ENGATE:
        return 'N', (cx, cy)
    return marcha_perto, layout_marchas[marcha_perto]

def obter_torque_motor(rpm):
    if rpm < 400 or rpm > RPM_MAX:
        return 0.0
    return 280.0 - ((rpm - 4200.0) ** 2) * 0.000012

clock = pygame.time.Clock()
last_time = time.perf_counter()

# --- Main Loop
while True:
    now = time.perf_counter()
    dt = min(now - last_time, 0.1)
    last_time = now

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()
        elif event.type == pygame.MOUSEMOTION:
            mouse_pos = event.pos
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_SPACE:
                acelerador_pressionado = True
            elif event.key in (pygame.K_LCTRL, pygame.K_RCTRL):
                ctrl_pressionado = True
            elif event.key == pygame.K_e:
                motor_ligado = not motor_ligado
                engine_rpm = RPM_IDLE if motor_ligado else 0.0
        elif event.type == pygame.KEYUP:
            if event.key == pygame.K_SPACE:
                acelerador_pressionado = False
            elif event.key in (pygame.K_LCTRL, pygame.K_RCTRL):
                ctrl_pressionado = False
                marcha_atual, shifter_pos_travada = encontrar_marcha_mais_proxima(mouse_pos)

    # Embreagem: solta quando CTRL está pressionado, engata quando solta
    if ctrl_pressionado:
        clutch_engagement = max(0.0, clutch_engagement - CLUTCH_DISENGAGE_SPEED * dt)
    else:
        clutch_engagement = min(1.0, clutch_engagement + CLUTCH_ENGAGE_SPEED * dt)

    relacao_atual = RELACOES_MARCHA[marcha_atual]

    # --- 4. Longitudinal Forces
    if motor_ligado and marcha_atual != 'N' and clutch_engagement > 0.0:
        fator_acelerador = 1.0 if acelerador_pressionado else -0.25
        torque_roda = obter_torque_motor(engine_rpm) * relacao_atual * FINAL_DRIVE * clutch_engagement * fator_acelerador
        forca_trativa = torque_roda / RAIO_PNEU
    else:
        forca_trativa = 0.0

    # Resistência aerodinâmica e de rolamento opostas ao sentido do movimento
    if abs(car_velocity) > 0.01:
        sinal_vel = 1.0 if car_velocity > 0 else -1.0
        f_aero = C_AERODINAMICO * (car_velocity ** 2) * sinal_vel
        f_rol = C_ROLAMENTO * sinal_vel
        f_resistencia_total = f_aero + f_rol
    else:
        f_resistencia_total = 0.0

    # Vector force balance: tractive force drives the vehicle, while resistance opposes its motion
    forca_liquida = forca_trativa - f_resistencia_total
    aceleracao = forca_liquida / MASSA_CARRO
    car_velocity += aceleracao * dt

    # Absolute deadband used to keep the vehicle stationary
    if abs(car_velocity) < 0.05 and not acelerador_pressionado:
        if marcha_atual == 'N' or not motor_ligado or clutch_engagement < 0.1:
            car_velocity = 0.0

    # --- 5. Rotational Kinematics Synchronization ---
    if motor_ligado:
        if marcha_atual != 'N' and clutch_engagement > 0.0:
            rpm_transmissao = (abs(car_velocity) * 60.0 * abs(relacao_atual) * FINAL_DRIVE) / (2.0 * math.pi * RAIO_PNEU)

            if acelerador_pressionado:
                rpm_alvo = max(rpm_transmissao, RPM_STALL - 50.0)
                engine_rpm += (rpm_alvo - engine_rpm) * clutch_engagement * 15.0 * dt
            else:
                rpm_alvo = rpm_transmissao
                if abs(car_velocity) < 0.2 and clutch_engagement > 0.3:
                    engine_rpm += (rpm_alvo - engine_rpm) * clutch_engagement * 25.0 * dt
                else:
                    engine_rpm += (rpm_alvo - engine_rpm) * clutch_engagement * 15.0 * dt

            if acelerador_pressionado and clutch_engagement < 0.9:
                engine_rpm += ACCEL_RPM_SEC * dt * (1.0 - clutch_engagement)

            if engine_rpm < RPM_STALL and clutch_engagement > 0.5:
                rpm_minimo_sobrevivencia = (RPM_STALL * 2.0 * math.pi * RAIO_PNEU) / (60.0 * abs(relacao_atual) * FINAL_DRIVE)
                if abs(car_velocity) < rpm_minimo_sobrevivencia * 0.8:
                    print(">> MOTOR MORREU (STALL EM MARCHA RÉ/FRENTE) <<")
                    motor_ligado = False
                    engine_rpm = 0.0
        else:
            if acelerador_pressionado:
                engine_rpm += ACCEL_RPM_SEC * dt
            else:
                engine_rpm -= DECEL_RPM_SEC * dt

            if engine_rpm < RPM_IDLE:
                engine_rpm += (RPM_IDLE - engine_rpm) * 8.0 * dt

        if engine_rpm >= RPM_MAX:
            engine_rpm = RPM_MAX - 180.0

    # --- 6. Optimized Graphical Rendering ---
    screen.fill(COLOR_BG)
    velocidade_kmh = car_velocity * 3.6

    pygame.draw.rect(screen, COLOR_PANEL, (50, 50, 450, 300), border_radius=10)

    txt_vel = font_large.render(f"{int(round(abs(velocidade_kmh)))} km/h", True, COLOR_TEXT)
    screen.blit(txt_vel, (80, 80))

    rpm_display_color = COLOR_ALERT if engine_rpm > 6000 else (COLOR_NEEDLE if not motor_ligado else COLOR_TEXT)
    rpm_text = f"RPM: {int(engine_rpm)}" if motor_ligado else "MOTOR DESLIGADO"
    txt_rpm = font_medium.render(rpm_text, True, rpm_display_color)
    screen.blit(txt_rpm, (80, 140))

    txt_marcha = font_large.render(f"MARCHA: {marcha_atual}", True, COLOR_GEAR_ACTIVE if marcha_atual != 'N' else COLOR_ALERT)
    screen.blit(txt_marcha, (80, 200))

    pygame.draw.rect(screen, (50, 50, 50), (80, 270, 200, 20))
    pygame.draw.rect(screen, COLOR_GEAR_ACTIVE, (80, 270, int(200 * clutch_engagement), 20))
    txt_fric = font_small.render(f"Fricção: {int(clutch_engagement * 100)}%", True, COLOR_TEXT)
    screen.blit(txt_fric, (290, 270))

    t_cx, t_cy = 270, 530
    pygame.draw.circle(screen, COLOR_PANEL, (t_cx, t_cy), 140)
    angulo_rpm = -225 + (engine_rpm / RPM_MAX) * 270
    rad_rpm = math.radians(angulo_rpm)
    end_x = int(t_cx + 120 * math.cos(rad_rpm))
    end_y = int(t_cy + 120 * math.sin(rad_rpm))
    pygame.draw.line(screen, COLOR_NEEDLE, (t_cx, t_cy), (end_x, end_y), 4)

    pygame.draw.rect(screen, COLOR_PANEL, (580, 50, 400, 670), border_radius=10)
    pygame.draw.line(screen, COLOR_SHIFTER_LINE, (cx - (dist_x * 2), cy), (cx + dist_x, cy), 10)

    for nome, pos in layout_marchas.items():
        pygame.draw.line(screen, COLOR_SHIFTER_LINE, (pos[0], cy), pos, 10)
        cor = COLOR_GEAR_ACTIVE if nome == marcha_atual else COLOR_TEXT
        pygame.draw.circle(screen, COLOR_BG, pos, 25)
        pygame.draw.circle(screen, cor, pos, 25, 2)
        txt = font_medium.render(nome, True, cor)
        screen.blit(txt, txt.get_rect(center=pos))

    pos_manopla = mouse_pos if ctrl_pressionado else shifter_pos_travada
    pygame.draw.circle(screen, COLOR_NEEDLE if ctrl_pressionado else COLOR_GEAR_ACTIVE, pos_manopla, 12)

    txt_info1 = font_small.render("Simulador Concept S - V14:", True, COLOR_TEXT_MUTED)
    txt_info2 = font_small.render("1. ESPAÇO: Acelerador | 2. CTRL: Embreagem + Movimento do Mouse | 3. TECLA E: Ignição", True, COLOR_TEXT_MUTED)
    screen.blit(txt_info1, (50, 700))
    screen.blit(txt_info2, (50, 725))

    pygame.display.flip()
    clock.tick(60)
