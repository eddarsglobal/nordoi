# NORDOI APP-058 — Registre exclusif des accusés d'admission signés
Candidat de recherche, 30 novembre 2026. Parent exact APP-057 3cca23ff8d73ac9931a801b7d9f19d50e5f11f86, PR #210, C20 22/22 SUCCESS, 5240 tests, 32 assertions.
Décision : https://github.com/eddarsglobal/nordoi/pull/210#issuecomment-7289078944

Réemploi du protocole APP-048 et du vérificateur APP-057. Enregistrement exclusif d'une attente par nonce, lié au défi intégral et à la clé publique du destinataire épinglée. Validation cryptographique et rejeu isolé des quatre membres exacts du candidat avant création exclusive du marqueur accepted. Publication sans écrasement du contexte START, des quatre membres et du reçu COMPLETE liant les empreintes, le journal, le plan et la tête. Audit autonome du registre par rejeu en lecture seule. Déclaration identique : DUPLICATE_ACK_BLOCKED; déclaration authentique différente : CONTRADICTORY_SIGNED_ACK_BLOCKED, première décision intacte, conflit non persisté. Interruption après claim : blocage permanent sans effacement ni reprise automatique. Fixtures APP-058 isolées des fixtures historiques.

Périmètre : exclusivité par nonce dans un registre local stable partagé par processus coopérants. Un conflit désigne deux déclarations signées distinctes sous le même contexte; il ne démontre pas à lui seul un conflit sémantique ou une fraude. La décision et les preuves retenues sont vérifiables mais ne constituent pas une attestation indépendante de l'admission historique ni de l'état distant. Aucune conservation du candidat contradictoire à ce stade. Aucun anti-rejeu distribué, antirollback global, durabilité après panne physique, garde indépendante de clés ou vérification du journal vivant. Aucune autorité d'exécution, libération, réinitialisation, admission native, production ou fusion. Sources historiques et RoadMap centrale inchangées.

Gate : 12 nouveaux tests et 1310 régressions par OS, 1322 par OS, 5288 attendus et 32 assertions. 60 suites. Budget CI 330 minutes Windows et 180 autres. Contrôles machine déterministes des neuf fonctions du Bureau, non indépendants.
APP058_FORMAL_BUREAU_CERTIFICATION=NOT_CERTIFIED
R6F=IN_PROGRESS_UNCERTIFIED
R6G=LOCKED_BY_SEQUENCE
NATIVE_ADMISSION_GATES=12_UNMET
PRODUCTION=NOT_AUTHORIZED
MERGE=NONE
PR=DRAFT
