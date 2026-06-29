import flet as ft

def main(page: ft.Page):
    page.title = "Aplikasi Zuber Jaya"
    page.theme_mode = "dark"
    page.horizontal_alignment = "center"
    page.vertical_alignment = "center"

    # Fungsi untuk berpindah halaman (Routing)
    def route_change(route):
        page.views.clear()
        
        # --- HALAMAN UTAMA (DASHBOARD) ---
        if page.route == "/":
            page.views.append(
                ft.View(
                    "/",
                    [
                        ft.Container(height=20),
                        ft.Text("📱 ZUBER JAYA APP", size=28, weight="bold", color="cyan", text_align="center"),
                        ft.Text("Silakan pilih menu di bawah:", size=16, color="white70", text_align="center"),
                        ft.Divider(),
                        ft.Container(height=20),
                        ft.Button(
                            content=ft.Text("🛒 ZUBER JAYA POS", weight="bold"),
                            on_click=lambda _: page.go("/kasir"),
                            bgcolor="green", color="white", width=300, height=55
                        ),
                        ft.Container(height=15),
                        ft.Button(
                            content=ft.Text("📝 CATATAN (Hutang & Paket)", weight="bold"),
                            on_click=lambda _: page.go("/catatan"),
                            bgcolor="blue", color="white", width=300, height=55
                        ),
                        ft.Container(height=15),
                        ft.Button(
                            content=ft.Text("📶 CEK KUOTA XL", weight="bold"),
                            on_click=lambda _: page.go("/kuota"),
                            bgcolor="orange", color="white", width=300, height=55
                        ),
                        ft.Container(height=40),
                        ft.Text("Versi 1.0 Fix | Zuber Jaya", size=12, color="white30")
                    ],
                    horizontal_alignment="center",
                    vertical_alignment="center"
                )
            )

        # --- HALAMAN KASIR (ZUBER JAYA POS) ---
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

            input_produk = ft.TextField(label="Ketik Nama Produk", width=300, border_color="green")
            teks_hasil = ft.Text("", color="yellow", size=14)

            page.views.append(
                ft.View(
                    "/kasir",
                    [
                        ft.AppBar(title=ft.Text("Zuber Jaya POS"), bgcolor="green"),
                        ft.Container(height=10),
                        ft.Text("🛒 KASIR ZUBER JAYA", size=22, weight="bold", color="green"),
                        ft.Divider(),
                        ft.Container(height=20),
                        input_produk,
                        ft.Container(height=15),
                        ft.Button(
                            content=ft.Text("SIMPAN TRANSAKSI", weight="bold"),
                            on_click=simpan_klik,
                            bgcolor="green", color="white", width=300, height=55
                        ),
                        ft.Container(height=15),
                        teks_hasil,
                        ft.Container(height=30),
                        ft.ElevatedButton("⬅️ Kembali ke Menu Utama", on_click=lambda _: page.go("/"))
                    ],
                    horizontal_alignment="center"
                )
            )

        # --- HALAMAN CATATAN (Hutang & Paket) ---
        elif page.route == "/catatan":
            page.views.append(
                ft.View(
                    "/catatan",
                    [
                        ft.AppBar(title=ft.Text("Catatan Hutang & Paket"), bgcolor="blue"),
                        ft.Container(height=10),
                        ft.Text("📝 MODUL CATATAN", size=22, weight="bold", color="blue"),
                        ft.Divider(),
                        ft.Container(height=20),
                        ft.Text("Halaman Catatan Hutang & Paket akan dipasang di sini.", color="white70"),
                        ft.Container(height=30),
                        ft.ElevatedButton("⬅️ Kembali ke Menu Utama", on_click=lambda _: page.go("/"))
                    ],
                    horizontal_alignment="center"
                )
            )

        # --- HALAMAN CEK KUOTA XL ---
        elif page.route == "/kuota":
            page.views.append(
                ft.View(
                    "/kuota",
                    [
                        ft.AppBar(title=ft.Text("Cek Kuota XL"), bgcolor="orange"),
                        ft.Container(height=10),
                        ft.Text("📶 CEK KUOTA XL", size=22, weight="bold", color="orange"),
                        ft.Divider(),
                        ft.Container(height=20),
                        ft.Text("Fitur Cek Kuota XL akan dipasang di sini.", color="white70"),
                        ft.Container(height=30),
                        ft.ElevatedButton("⬅️ Kembali ke Menu Utama", on_click=lambda _: page.go("/"))
                    ],
                    horizontal_alignment="center"
                )
            )
        
        page.update()

    def view_pop(view):
        page.views.pop()
        top_view = page.views[-1]
        page.go(top_view.route)

    page.on_route_change = route_change
    page.on_view_pop = view_pop
    page.go(page.route)

ft.app(target=main)
