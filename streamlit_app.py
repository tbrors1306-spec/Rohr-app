import math

class RohrbauProfiEngine:
    """
    High-End Engineering Core für Großrohrleitungsbau.
    Integriert iterative hydraulische Lösungen und temperaturabhängige Materialfestigkeit.
    """

    def __init__(self):
        # Material-Datenbank (Beispielwerte für gängige Stähle)
        # Struktur: {Material: {Temp_C: Yield_Strength_MPa}}
        self.material_db = {
            "S235JR": {20: 235, 100: 215, 200: 195, 300: 175},
            "P265GH": {20: 265, 100: 240, 200: 220, 300: 190},
            "1.4404 (316L)": {20: 220, 100: 190, 200: 175, 300: 160}
        }

    def get_material_stress(self, material, temp_c):
        """
        Interpoliert die Streckgrenze basierend auf der Betriebstemperatur.
        Ein 'Must-Have' für echte Engineering-Apps.
        """
        props = self.material_db.get(material)
        if not props:
            return None
        
        # Einfache Interpolation oder Nearest-Neighbor für Robustheit
        temps = sorted(props.keys())
        if temp_c <= temps[0]: return props[temps[0]]
        if temp_c >= temps[-1]: return props[temps[-1]]
        
        # Lineare Interpolation
        for i in range(len(temps)-1):
            if temps[i] <= temp_c <= temps[i+1]:
                t1, t2 = temps[i], temps[i+1]
                s1, s2 = props[t1], props[t2]
                return s1 + (s2 - s1) * (temp_c - t1) / (t2 - t1)
        return 235 # Fallback

    def colebrook_white_solver(self, reynolds, roughness_mm, diameter_mm):
        """
        Löst die Colebrook-White-Gleichung iterativ (Newton-Raphson).
        Das ist der Gold-Standard, den einfache Apps oft vermeiden.
        
        1 / sqrt(f) = -2 * log10( (k/D)/3.7 + 2.51 / (Re * sqrt(f)) )
        """
        if reynolds < 2300:
            return 64 / reynolds # Laminar
        
        # Startwert nach Haaland-Approximation (für schnelle Konvergenz)
        rel_rough = (roughness_mm / 1000) / (diameter_mm / 1000)
        
        if rel_rough <= 0: # Glattes Rohr
             f_guess = 0.3164 / (reynolds**0.25)
        else:
             f_guess = (-1.8 * math.log10((rel_rough/3.7)**1.11 + 6.9/reynolds))**-2

        # Newton-Raphson Iteration für maximale Präzision
        f = f_guess
        for _ in range(10): # Max 10 Iterationen reichen meistens
            try:
                term = 2.51 / (reynolds * math.sqrt(f))
                g_f = -2.0 * math.log10(rel_rough / 3.7 + term) - 1.0 / math.sqrt(f)
                dg_f = -2.0 / math.log(10) * (1.0 / (rel_rough / 3.7 + term)) * (-0.5 * term / f) + 0.5 * f**(-1.5)
                new_f = f - g_f / dg_f
                if abs(new_f - f) < 1e-6:
                    return new_f
                f = new_f
            except ValueError:
                return f_guess # Fallback bei mathematischen Fehlern
                
        return f

    def calculate_comprehensive_pressure_drop(self, flow_m3_h, diameter_mm, length_m, roughness_mm, fluid_density, fluid_viscosity_cst):
        """
        Berechnet den Druckverlust inkl. Strömungsgeschwindigkeit und Reynolds-Zahl.
        """
        # 1. Geometrie & Geschwindigkeit
        area = math.pi * ((diameter_mm / 1000) / 2)**2
        velocity = (flow_m3_h / 3600) / area
        
        # 2. Reynolds Zahl (Re = (v * D) / nu)
        # nu (Kinematische Viskosität) in m^2/s = cSt * 1e-6
        kinematic_visc_m2s = fluid_viscosity_cst * 1e-6
        reynolds = (velocity * (diameter_mm / 1000)) / kinematic_visc_m2s
        
        # 3. Rohrreibungszahl (Lambda)
        friction_factor = self.colebrook_white_solver(reynolds, roughness_mm, diameter_mm)
        
        # 4. Druckverlust (Darcy-Weisbach)
        # dp = lambda * (L/D) * (rho/2) * v^2
        dp_pa = friction_factor * (length_m / (diameter_mm / 1000)) * (fluid_density / 2) * velocity**2
        dp_bar = dp_pa / 100000
        
        return {
            "velocity_m_s": round(velocity, 2),
            "reynolds": round(reynolds, 0),
            "friction_factor_lambda": round(friction_factor, 5),
            "pressure_drop_bar": round(dp_bar, 4),
            "status": "OK" if velocity < 5 else "WARNUNG: Hohe Geschwindigkeit!"
        }

# Instanzieren für den direkten Gebrauch
engine = RohrbauProfiEngine()

# --- BEISPIEL TEST (Simulation) ---
# Medium: Wasser bei 20°C (Viskosität ~1 cSt), Rohr DN150
result = engine.calculate_comprehensive_pressure_drop(
    flow_m3_h=100, 
    diameter_mm=150, 
    length_m=500, 
    roughness_mm=0.045, # Stahl neu
    fluid_density=998, 
    fluid_viscosity_cst=1.0
)

# Materialcheck bei hoher Temperatur
mat_stress = engine.get_material_stress("P265GH", 250)

print(f"--- ENGINEERING REPORT ---")
print(f"Druckverlust: {result['pressure_drop_bar']} bar")
print(f"Strömungsgeschwindigkeit: {result['velocity_m_s']} m/s (Regime: {'Turbulent' if result['reynolds']>4000 else 'Laminar'})")
print(f"Exakte Lambda-Berechnung: {result['friction_factor_lambda']}")
print(f"Zulässige Spannung P265GH bei 250°C: {round(mat_stress, 1)} MPa (reduziert von 265 MPa)")
