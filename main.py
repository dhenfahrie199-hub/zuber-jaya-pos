import flet as ft

def main(page: ft.Page):
    page.title = "Aplikasi Zuber Jaya"
    page.theme_mode = "dark"
    page.horizontal_alignment = "center"
    page.vertical_alignment = "center" 

    def buka_modul(e):
        nama_modul = e.control.data 
        page.snack_bar = ft.SnackBar(
            ft.Text(f"🚀 Membuka {nama_modul}...\n(Mesin fitur ini sedang kita rakit!)", weight="bold"),
            bgcolor="green"
        )
        page.snack_bar.open = True
        page.update()

    judul = ft.Text("📱 ZUBER JAYA APP", size=30, weight="bold", color="cyan")
    subjudul = ft.Text("Silakan pilih menu di bawah:", size=16, color="white70")
    
    btn_pos = ft.Button(
        content=ft.Text("🛒 ZUBER JAYA POS", weight="bold"), 
        on_click=buka_modul, data="Modul Kasir Zuber Jaya", bgcolor="green", color="white", width=300, height=55
    )
    
    btn_catatan = ft.Button(
        content=ft.Text("📝 CATATAN (Hutang & Paket)", weight="bold"), 
        on_click=buka_modul, data="Modul Catatan", bgcolor="blue", color="white", width=300, height=55
    )

    btn_kuota = ft.Button(
        content=ft.Text("📶 CEK KUOTA XL", weight="bold"), 
        on_click=buka_modul, data="Modul Cek Kuota", bgcolor="orange", color="white", width=300, height=55
    )

    page.add(
        judul, subjudul, ft.Divider(), ft.Container(height=10),
        btn_pos, ft.Container(height=10), btn_catatan, ft.Container(height=10), btn_kuota
    )

ft.app(target=main)
