from .base import PendingAdapter
from .fmv import FMVAdapter

PENDING = [
    ("lpf", "Liga Profesional de Fútbol (Primera, Reserva, juveniles, femenino)", "futbol", "https://www.ligaprofesional.ar/", "Adaptador pendiente: las capturas son texto de página; falta definir la fuente estructurada/autorizada y revisar términos de uso."),
    ("afa", "AFA", "futbol", "https://www.afa.com.ar/", "Pendiente: acceso y términos sin verificar."),
    ("copaargentina", "Copa Argentina", "futbol", "https://www.copaargentina.org/", "Pendiente."),
    ("conmebol", "CONMEBOL", "futbol", "https://www.conmebol.com/", "Pendiente: acceso sin verificar."),
    ("adc", "Asociación de Clubes de Básquetbol (Liga Argentina)", "basquet", "https://webadc.gesdeportiva.es/laligaargentina/fixture", "Pendiente: la captura incluye URLs de partido; falta confirmar endpoint estable."),
    ("paren", "Paren la Pelota Futsal", "futsal", "https://parenlapelotafutsal.com.ar/", "Pendiente."),
    ("femebal", "FEMEBAL (handball)", "handball", "https://www.femebal.com/tournament-tracker/", "Pendiente."),
    ("ahba", "Asociación de Hockey de Buenos Aires", "hockey", "https://www.buenosaireshockey.ar/", "Pendiente."),
    ("sinte", "Sinté (hockey)", "hockey", "https://www.sinte.ar/club/racing-club", "Pendiente."),
    ("racing", "Racing Club (sitio oficial)", "institucional", "https://www.racingclub.com.ar/", "Pendiente."),
]

def default_adapters():
    return [FMVAdapter()] + [PendingAdapter(*p) for p in PENDING]
