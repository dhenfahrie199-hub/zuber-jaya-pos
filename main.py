import flet as ft

def main(page: ft.Page):
    page.title = "Aplikasi Zuber Jaya"
    page.theme_mode = "dark"
    page.horizontal_alignment = "center"
    page.vertical_alignment = "center"

    # --- FUNGSI NAVIGASI PINDAH HALAMAN ---
    def route_change(route):
        page.views.clear()
        
        # Halaman Menu Utama (Dashboard)
        if page.route == "/":
            page.views.append(
                ft.View(
                    "/",
                    [
                        ft.Text("📱 ZUBER JAYA APP", size=30, weight="bold", color="cyan", text_align="center"),
                        ft.Text("Silakan pilih menu di bawah:", size=16, color="white70", text_align="center"),
                        ft.Divider(),
                        ft.Container(height=10),
                        ft.Button(
                            content=ft.Text("🛒 ZUBER JAYA POS", weight="bold"),
                            on_click=lambda _: page.go("/kasir"),
                            bgcolor="green", color="white", width=300, height=55
                        ),
                        ft.Container(height=10),
                        ft.Button(
                            content=ft.Text("📝 CATATAN (Hutang & Paket)", weight="bold"),
                            on_click=lambda _: page.snack_bar.show(), # Sementara placeholder
                            bgcolor="blue", color="white", width=300, height=55
                        ),
                        ft.Container(height=10),
                        ft.Button(
                            content=ft.Text("📶 CEK KUOTA XL", weight="bold"),
                            on_click=lambda _: page.snack_bar.show(), # Sementara placeholder
                            bgcolor="orange", color="white", width=300, height=55
                        ),
                    ],
                    horizontal_alignment="center",
                    vertical_alignment="center"
                )
            )
            
        # Halaman Kasir (Zuber Jaya POS)
        elif page.route == "/kasir":
            def simpan_klik(e):
                if not input_produk.value:
                    teks_hasil.value = "❌ Nama produk tidak boleh kosong!"
                    teks_hasil.color = "red"
                else:
                    teks_hasil.value = f"✅ {input_produk.value} berhasil ditambahkan!"
                    teks_hasil.color = "green"
                    input_produk.value = ""
                page.update()

            input_produk = ft.TextField(label="Ketik Nama Produk", width=300)
            teks_hasil = ft.Text("", color="yellow")
            
            page.views.append(
                ft.View(
                    "/kasir",
                    [
                        ft.AppBar(title=ft.Text("Zuber Jaya POS"), bgcolor="green"),
                        ft.Text("🛒 ZUBER JAYA POS", size=24, weight="bold", color="cyan"),
                        ft.Divider(),
                        input_produk,
                        ft.Button(
                            content=ft.Text("SIMPAN TRANSAKSI", weight="bold"),
                            on_click=simpan_klik,
                            bgcolor="green", color="white", width=300
                        ),
                        ft.Container(height=10),
                        teks_hasil,
                        ft.ElevatedButton("⬅️ Kembali ke Menu Utama", on_click=lambda _: page.go("/"))
                    ],
                    horizontal_alignment="center"
                )
            )
        page.update()

    page.on_route_change = route_change
    page.go(page.route)

ft.app(target=main)
