"""
Transformation de Helmert 2D (similitude plane - 4 paramètres)

DEUX formes de formule selon le sens de conversion, tel que vérifié
empiriquement sur les fichiers Excel :

  Form 1 — pour "Lambert → Local" (et "GPS → Cadastre") :
    X_dst = b * (X_src - Gx_src) - a * (Y_src - Gy_src) + Gx_dst
    Y_dst = a * (X_src - Gx_src) + b * (Y_src - Gy_src) + Gy_dst

  Form 2 — pour "Local → Lambert" (et "Cadastre → GPS") :
    X_dst = b * (X_src - Gx_src) + a * (Y_src - Gy_src) + Gx_dst
    Y_dst = -a * (X_src - Gx_src) + b * (Y_src - Gy_src) + Gy_dst

Où :
    a = scale * sin(rotation),  b = scale * cos(rotation)
    (Gx_src, Gy_src) = barycentre dans le système source
    (Gx_dst, Gy_dst) = barycentre dans le système destination
"""


def helmert_2d(x_src, y_src, a, b, Gx_src, Gy_src, Gx_dst, Gy_dst, formula_form='form1'):
    """
    Applique la transformation de Helmert 2D.

    Args:
        x_src, y_src   : coordonnées dans le système source
        a, b           : coefficients de Helmert
        Gx_src, Gy_src : barycentre dans le système source
        Gx_dst, Gy_dst : barycentre dans le système destination
        formula_form   : 'form1' (Lambert→Local) ou 'form2' (Local→Lambert)

    Returns:
        (x_dst, y_dst) : coordonnées dans le système destination
    """
    dx = x_src - Gx_src
    dy = y_src - Gy_src

    if formula_form == 'form1':
        # Formule pour Lambert → Local (et GPS → Cadastre)
        x_dst = b * dx - a * dy + Gx_dst
        y_dst = a * dx + b * dy + Gy_dst
    else:
        # Formule pour Local → Lambert (et Cadastre → GPS)
        x_dst = b * dx + a * dy + Gx_dst
        y_dst = -a * dx + b * dy + Gy_dst

    return x_dst, y_dst


def formula_form_for(source_system):
    """
    Retourne la forme de formule à utiliser selon le système source.

    Les systèmes "globaux" (Lambert, GPS) en entrée → Form 1
    Les systèmes "locaux" (Local, Cadastre) en entrée → Form 2
    """
    if source_system in ('Lambert', 'GPS'):
        return 'form1'
    else:
        return 'form2'


def emq_quality(emq_cm):
    """
    Retourne la catégorie de qualité d'une transformation selon son EMQ.

    Returns:
        str : 'excellent', 'bon', 'moyen', 'faible', 'mauvais'
    """
    if emq_cm <= 5:
        return 'excellent'
    elif emq_cm <= 15:
        return 'bon'
    elif emq_cm <= 50:
        return 'moyen'
    elif emq_cm <= 200:
        return 'faible'
    else:
        return 'mauvais'


EMQ_COLORS = {
    'excellent': '#2ecc71',
    'bon':       '#27ae60',
    'moyen':     '#f39c12',
    'faible':    '#e67e22',
    'mauvais':   '#e74c3c',
}

EMQ_LABELS = {
    'excellent': 'Excellent (≤ 5 cm)',
    'bon':       'Bon (≤ 15 cm)',
    'moyen':     'Moyen (≤ 50 cm)',
    'faible':    'Faible (≤ 200 cm)',
    'mauvais':   'Mauvais (> 200 cm)',
}
