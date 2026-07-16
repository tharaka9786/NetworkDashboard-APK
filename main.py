import flet as ft
import socket
import subprocess
import urllib.request
import speedtest
import time
import sys
import certifi

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip_address = s.getsockname()[0]
        s.close()
        return ip_address
    except Exception:
        return "Unknown"

def get_public_ip():
    try:
        return urllib.request.urlopen('https://api.ipify.org', timeout=3).read().decode('utf8')
    except Exception:
        return "Could not determine"

def get_mac_address(local_ip):
    try:
        # Prevent crash on Android where this isn't easily accessible
        if sys.platform != "win32":
            return "Restricted on mobile"
            
        output = subprocess.check_output(['ipconfig', '/all']).decode('utf-8', errors='ignore')
        blocks = output.split('\r\n\r\n')
        for block in blocks:
            if local_ip in block:
                for line in block.split('\n'):
                    if "Physical Address" in line:
                        return line.split(":")[1].strip().replace('-', ':').upper()
        return "MAC not found for active IP"
    except Exception:
        return "Restricted on mobile"

def get_network_ssid():
    try:
        if sys.platform != "win32":
            return "Requires Location Perm"
            
        output = subprocess.check_output(['netsh', 'wlan', 'show', 'interfaces'], creationflags=subprocess.CREATE_NO_WINDOW).decode('utf-8', errors='ignore')
        for line in output.split('\n'):
            if "SSID" in line and "BSSID" not in line:
                return line.split(":")[1].strip()
        return "Not connected to WiFi"
    except Exception:
        return "Unknown SSID"

def evaluate_suitability(download_mbps, upload_mbps, ping):
    scores = {}
    
    # 1. General Gaming
    if ping < 50: scores["Gaming"] = (1.0, "Excellent", ft.Colors.GREEN_400)
    elif ping < 100: scores["Gaming"] = (0.8, "Good", ft.Colors.LIGHT_GREEN_400)
    elif ping < 150: scores["Gaming"] = (0.5, "Fair", ft.Colors.ORANGE_400)
    else: scores["Gaming"] = (0.2, "Poor", ft.Colors.RED_400)
        
    # 2. Video Streaming
    if download_mbps > 3.0: scores["Streaming"] = (1.0, "Excellent (4K+)", ft.Colors.GREEN_400)
    elif download_mbps > 0.6: scores["Streaming"] = (0.8, "Good (1080p)", ft.Colors.LIGHT_GREEN_400)
    elif download_mbps > 0.2: scores["Streaming"] = (0.5, "Fair (SD)", ft.Colors.ORANGE_400)
    else: scores["Streaming"] = (0.2, "Poor (Buffering)", ft.Colors.RED_400)

    # 3. Video Calls
    if download_mbps > 1.0 and upload_mbps > 1.0 and ping < 100: scores["Calls"] = (1.0, "Excellent", ft.Colors.GREEN_400)
    elif download_mbps > 0.4 and upload_mbps > 0.4 and ping < 150: scores["Calls"] = (0.7, "Good", ft.Colors.LIGHT_GREEN_400)
    elif download_mbps > 0.1 and upload_mbps > 0.1: scores["Calls"] = (0.4, "Fair", ft.Colors.ORANGE_400)
    else: scores["Calls"] = (0.2, "Poor", ft.Colors.RED_400)

    # 4. Web Browsing
    if download_mbps > 2.0: scores["Browsing"] = (1.0, "Excellent", ft.Colors.GREEN_400)
    elif download_mbps > 0.5: scores["Browsing"] = (0.8, "Good", ft.Colors.LIGHT_GREEN_400)
    elif download_mbps > 0.1: scores["Browsing"] = (0.5, "Fair", ft.Colors.ORANGE_400)
    else: scores["Browsing"] = (0.2, "Poor", ft.Colors.RED_400)
    
    return scores

def main(page: ft.Page):
    page.title = "Network Dashboard"
    page.theme_mode = ft.ThemeMode.DARK
    page.padding = 20
    page.scroll = "auto"
    page.window_width = 400
    page.window_height = 800
    page.bgcolor = "#0f172a"
    
    # Glassmorphism aesthetic card
    def GlassCard(content, padding=20):
        return ft.Container(
            content=content,
            bgcolor="#1e293b",
            border_radius=15,
            padding=padding,
            border=ft.border.all(1, "#334155"),
            shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color="#00000040")
        )

    # HEADER
    header = ft.Text("Network Dashboard", size=28, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)
    
    # NETWORK INFO SECTION
    info_column = ft.Column(spacing=10)
    
    def info_row(icon, title, value, color=ft.Colors.BLUE_400):
        return ft.Row([
            ft.Icon(icon, color=color, size=24),
            ft.Column([
                ft.Text(title, size=12, color=ft.Colors.GREY_400, weight=ft.FontWeight.W_500),
                ft.Text(value, size=16, color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD)
            ], spacing=2)
        ])

    info_card = GlassCard(ft.Column([
        ft.Text("Device & Network", size=18, weight=ft.FontWeight.W_600, color=ft.Colors.WHITE),
        ft.Divider(color="#334155"),
        info_column
    ], spacing=15))

    # SPEED TEST SECTION
    speed_button = ft.ElevatedButton(
        "Run Speed Test",
        icon=ft.icons.SPEED,
        style=ft.ButtonStyle(
            color=ft.Colors.WHITE,
            bgcolor=ft.Colors.BLUE_600,
            shape=ft.RoundedRectangleBorder(radius=10),
            padding=ft.padding.all(15)
        )
    )

    download_text = ft.Text("0.00", size=24, weight=ft.FontWeight.BOLD, color=ft.Colors.GREEN_400)
    upload_text = ft.Text("0.00", size=24, weight=ft.FontWeight.BOLD, color=ft.Colors.BLUE_400)
    ping_text = ft.Text("0", size=24, weight=ft.FontWeight.BOLD, color=ft.Colors.ORANGE_400)
    status_text = ft.Text("Ready", size=14, color=ft.Colors.GREY_400, italic=True)

    speed_card = GlassCard(ft.Column([
        ft.Text("Speed Test", size=18, weight=ft.FontWeight.W_600, color=ft.Colors.WHITE),
        ft.Divider(color="#334155"),
        ft.Row([
            ft.Column([ft.Text("Download (MB/s)", size=12, color=ft.Colors.GREY_400), download_text], alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Container(width=1, height=40, bgcolor="#334155"),
            ft.Column([ft.Text("Upload (MB/s)", size=12, color=ft.Colors.GREY_400), upload_text], alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Container(width=1, height=40, bgcolor="#334155"),
            ft.Column([ft.Text("Ping (ms)", size=12, color=ft.Colors.GREY_400), ping_text], alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
        ], alignment=ft.MainAxisAlignment.SPACE_EVENLY),
        ft.Container(height=10),
        ft.Row([speed_button, status_text], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
    ]))

    # SUITABILITY SECTION
    suitability_column = ft.Column(spacing=15)
    suitability_card = GlassCard(ft.Column([
        ft.Text("Suitability", size=18, weight=ft.FontWeight.W_600, color=ft.Colors.WHITE),
        ft.Divider(color="#334155"),
        suitability_column
    ]), padding=20)
    
    suitability_card.visible = False

    def create_suitability_row(title, icon):
        score_text = ft.Text("Waiting...", size=14, color=ft.Colors.GREY_400, weight=ft.FontWeight.BOLD)
        progress = ft.ProgressBar(value=0, color=ft.Colors.BLUE_400, bgcolor="#334155", height=8, border_radius=4)
        
        row = ft.Column([
            ft.Row([
                ft.Row([ft.Icon(icon, size=18, color=ft.Colors.GREY_400), ft.Text(title, size=14, color=ft.Colors.WHITE)]),
                score_text
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            progress
        ])
        return row, progress, score_text

    gaming_row, gaming_prog, gaming_txt = create_suitability_row("General Gaming", ft.icons.SPORTS_ESPORTS)
    stream_row, stream_prog, stream_txt = create_suitability_row("Video Streaming", ft.icons.ONDEMAND_VIDEO)
    call_row, call_prog, call_txt = create_suitability_row("Video Calls", ft.icons.VIDEO_CAMERA_FRONT)
    web_row, web_prog, web_txt = create_suitability_row("Web Browsing", ft.icons.PUBLIC)

    suitability_column.controls.extend([gaming_row, stream_row, call_row, web_row])

    page.add(header, ft.Container(height=10), info_card, speed_card, suitability_card)

    def load_network_info():
        info_column.controls.clear()
        info_column.controls.append(ft.Row([ft.ProgressRing(width=20, height=20, stroke_width=2), ft.Text("Fetching network info...")]))
        page.update()
        
        local_ip = get_local_ip()
        pub_ip = get_public_ip()
        mac = get_mac_address(local_ip)
        ssid = get_network_ssid()

        info_column.controls.clear()
        info_column.controls.append(info_row(ft.icons.ROUTER, "Local IP", local_ip, ft.Colors.TEAL_400))
        info_column.controls.append(info_row(ft.icons.PUBLIC, "Public IP", pub_ip, ft.Colors.BLUE_400))
        info_column.controls.append(info_row(ft.icons.FINGERPRINT, "MAC Address", mac, ft.Colors.PURPLE_400))
        info_column.controls.append(info_row(ft.icons.WIFI, "SSID (Network)", ssid, ft.Colors.GREEN_400))
        page.update()

    def run_speed_test_ui(e):
        speed_button.disabled = True
        suitability_card.visible = False
        gaming_prog.value, stream_prog.value, call_prog.value, web_prog.value = 0, 0, 0, 0
        gaming_txt.value, stream_txt.value, call_txt.value, web_txt.value = "Waiting...", "Waiting...", "Waiting...", "Waiting..."
        
        status_text.value = "Initializing..."
        page.update()
        
        try:
            st = speedtest.Speedtest()
            status_text.value = "Finding best server..."
            page.update()
            st.get_best_server()
            
            status_text.value = "Testing download..."
            page.update()
            d_speed = st.download() / 8_000_000
            download_text.value = f"{d_speed:.2f}"
            page.update()

            status_text.value = "Testing upload..."
            page.update()
            u_speed = st.upload() / 8_000_000
            upload_text.value = f"{u_speed:.2f}"
            page.update()

            p_ping = st.results.ping
            ping_text.value = f"{p_ping:.0f}"
            status_text.value = "Finished!"
            
            # Animate suitability
            suitability_card.visible = True
            page.update()
            
            scores = evaluate_suitability(d_speed, u_speed, p_ping)
            
            def animate_progress(prog, txt_el, target_val, text, color):
                txt_el.value = text
                txt_el.color = color
                prog.color = color
                for i in range(1, 11):
                    time.sleep(0.05)
                    prog.value = (target_val / 10) * i
                    page.update()
            
            animate_progress(gaming_prog, gaming_txt, scores["Gaming"][0], scores["Gaming"][1], scores["Gaming"][2])
            animate_progress(stream_prog, stream_txt, scores["Streaming"][0], scores["Streaming"][1], scores["Streaming"][2])
            animate_progress(call_prog, call_txt, scores["Calls"][0], scores["Calls"][1], scores["Calls"][2])
            animate_progress(web_prog, web_txt, scores["Browsing"][0], scores["Browsing"][1], scores["Browsing"][2])
            
        except Exception as ex:
            status_text.value = f"Error: {ex}"
        finally:
            speed_button.disabled = False
            page.update()

    speed_button.on_click = run_speed_test_ui
    
    # Run async fetch on load
    load_network_info()

if __name__ == "__main__":
    ft.run(target=main, view=ft.AppView.WEB_BROWSER)
