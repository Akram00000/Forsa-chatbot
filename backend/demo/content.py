"""Fictional documents for the public demo. They describe an invented operator, not Algérie Télécom's real offers."""

NOTICE_FR = "Document fictif de démonstration. Les offres, prix et procédures sont inventés."
NOTICE_AR = "وثيقة تجريبية خيالية. العروض والأسعار والإجراءات من نسج الخيال."

FRENCH = {
    "Offre Fibre Maison (demo).pdf": [
        ("Offre Fibre Maison", [
            "La Fibre Maison est l'offre Internet très haut débit destinée aux particuliers raccordés à la fibre optique (FTTH).",
            "Trois débits sont proposés : Fibre 100 Mbps à 2 400 DA par mois, Fibre 300 Mbps à 3 600 DA par mois et Fibre 1 Gbps à 6 900 DA par mois.",
            "Chaque abonnement inclut un modem Wi-Fi 6 en prêt, l'installation gratuite et les appels illimités vers les fixes nationaux.",
            "L'engagement minimal est de 12 mois. Sans engagement, des frais d'installation de 3 000 DA s'appliquent.",
        ]),
        ("Éligibilité", [
            "L'éligibilité se vérifie avec l'adresse exacte du client ou le numéro de sa ligne fixe dans l'outil de couverture.",
            "Si l'adresse n'est pas encore raccordée, le client peut être inscrit sur la liste d'attente fibre et recevoir une offre ADSL en attendant.",
        ]),
    ],
    "Offre 4G Box (demo).pdf": [
        ("Offre 4G Box", [
            "La 4G Box est une solution Internet sans fil pour les zones non couvertes par la fibre ou l'ADSL.",
            "Forfaits disponibles : 4G Box 60 Go à 1 500 DA, 4G Box 150 Go à 2 500 DA et 4G Box Illimitée à 4 200 DA par mois.",
            "Le volume non consommé n'est pas reporté sur le mois suivant. Des recharges de 10 Go à 500 DA sont disponibles.",
            "Le routeur 4G est vendu 6 500 DA ou loué 300 DA par mois.",
        ]),
    ],
    "Pack Entreprise Pro (demo).pdf": [
        ("Pack Entreprise Pro", [
            "Le Pack Entreprise Pro s'adresse aux PME : fibre symétrique 200 Mbps, adresse IP fixe, 5 lignes téléphoniques et un support prioritaire 7j/7.",
            "Le prix est de 14 000 DA HT par mois avec un engagement de 24 mois.",
            "Une garantie de rétablissement en 8 heures ouvrées est incluse. En cas de dépassement, une pénalité de 10 % de la mensualité est créditée.",
            "Options : sauvegarde cloud 1 To à 1 800 DA, nom de domaine et 10 boîtes mail professionnelles à 900 DA.",
        ]),
    ],
    "Procedure changement d'offre (demo).pdf": [
        ("Procédure de changement d'offre", [
            "Étape 1 : vérifier l'identité du client avec sa pièce d'identité et son numéro de contrat.",
            "Étape 2 : contrôler qu'aucune facture n'est impayée ; un impayé bloque le changement d'offre.",
            "Étape 3 : vérifier l'éligibilité technique à la nouvelle offre.",
            "Étape 4 : saisir la demande dans le système de gestion et remettre au client le récapitulatif signé.",
            "Le changement vers une offre supérieure est effectif sous 48 heures. Le passage à une offre inférieure prend effet au début du cycle de facturation suivant.",
        ]),
    ],
    "Procedure resiliation (demo).pdf": [
        ("Procédure de résiliation", [
            "La résiliation se fait en agence sur présentation de la pièce d'identité du titulaire du contrat.",
            "Pendant la période d'engagement, des frais de résiliation anticipée égaux à 50 % des mensualités restantes s'appliquent.",
            "Le modem et le routeur prêtés doivent être restitués dans un délai de 15 jours, sinon ils sont facturés.",
            "Le dernier mois est facturé au prorata des jours utilisés.",
        ]),
    ],
    "Procedure reclamation et derangement (demo).pdf": [
        ("Réclamations et dérangements", [
            "Une réclamation peut être déposée au centre d'appel, en agence ou dans l'espace client en ligne. Un numéro de ticket est toujours remis au client.",
            "Pour un dérangement Internet, l'agent effectue d'abord le diagnostic à distance (redémarrage du modem, test de ligne).",
            "Si le problème persiste, une intervention technique est planifiée sous 72 heures pour les particuliers et 8 heures pour les entreprises.",
            "Une compensation d'un jour d'abonnement par jour de coupure est accordée au-delà de 3 jours consécutifs.",
        ]),
    ],
    "Paiement et facturation (demo).pdf": [
        ("Paiement et facturation", [
            "Les factures sont émises le 1er de chaque mois et payables avant le 20.",
            "Moyens de paiement : en agence, par carte bancaire dans l'espace client, par carte CIB ou EDAHABIA, et par prélèvement automatique.",
            "Après 30 jours d'impayé, le débit est réduit ; après 60 jours, la ligne est suspendue jusqu'au règlement.",
            "Les clients peuvent demander un échéancier de paiement en agence pour les montants supérieurs à 10 000 DA.",
        ]),
    ],
}

ARABIC = {
    "عرض الألياف للمنزل (تجريبي).docx": [
        ("عرض الألياف للمنزل", [
            "عرض الألياف للمنزل هو عرض الإنترنت فائق السرعة للزبائن الموصولين بالألياف البصرية.",
            "السرعات المتاحة: 100 ميغابت بسعر 2400 دج شهريا، و300 ميغابت بسعر 3600 دج شهريا، و1 جيغابت بسعر 6900 دج شهريا.",
            "يشمل الاشتراك مودم واي فاي 6 على سبيل الإعارة والتركيب المجاني والمكالمات غير المحدودة نحو الهاتف الثابت الوطني.",
        ]),
    ],
    "إجراءات تقديم شكوى (تجريبي).docx": [
        ("إجراءات تقديم شكوى", [
            "يمكن تقديم الشكوى عبر مركز الاتصال أو في الوكالة أو عبر الفضاء الإلكتروني للزبون، ويحصل الزبون دائما على رقم تذكرة.",
            "في حالة عطل في الإنترنت يقوم العون أولا بتشخيص عن بعد ثم تبرمج زيارة تقنية خلال 72 ساعة.",
            "يمنح تعويض يوم اشتراك عن كل يوم انقطاع إذا تجاوز الانقطاع ثلاثة أيام متتالية.",
        ]),
    ],
    "الدفع والفوترة (تجريبي).docx": [
        ("الدفع والفوترة", [
            "تصدر الفواتير في اليوم الأول من كل شهر ويجب دفعها قبل اليوم العشرين.",
            "وسائل الدفع: في الوكالة، بالبطاقة البنكية في الفضاء الإلكتروني، ببطاقة الذهبية، أو بالاقتطاع الآلي.",
            "بعد 30 يوما من عدم الدفع تخفض السرعة، وبعد 60 يوما يعلق الخط إلى غاية التسديد.",
        ]),
    ],
}
