# NORDOI APP-063 — Portable Authenticated Contradiction Seal Chain Evidence Archive Engine

Parent exact APP-062 `e0c7a8120ea89b9c2a54f4129aba9e6934a87d3f`, PR #215, C20 26/26 jobs physiques, 22/22 contrôles logiques, 5480 tests et 32 assertions. Décision documentée: https://github.com/eddarsglobal/nordoi/pull/215#issuecomment-7382509431.

## Contrat
Composer APP-062 et le modèle APP-053 sans modifier les acquis. Archive JSON canonique déterministe, plan externe inchangé, journal, genèse, tête et empreintes externes obligatoires. Exactement cinq membres par décision APP-061: PARENT.json, CHILD.json, PLAN.json, START.json, COMPLETE.json. Base64 canonique, chemins dérivés des empreintes épinglées et d'une liste fixe. Maximum 64 transitions sous réserve du budget de 16 MiB décodés et 24 MiB archive. Vérification structurelle par rejeu APP-062 en dossier temporaire isolé, contrôle des sources avant publication exclusive hors registre et relecture de l'archive. Vérification détachée sans emplacement original; refus des substitutions même si l'archive est réépinglée mais le plan de confiance reste intact.

## Qualification
12 nouveaux tests, 1370 régressions par OS, 1382 tests par OS (5528 attendus), 65 suites par OS, 8 assertions par OS (32 attendues). Linux, Windows, macOS Intel et Apple Silicon; quatre lots Windows disjoints et agrégation stricte; 26 jobs physiques et 22 contrôles logiques, neuf contrôles machine Bureau, E8, Rust Test Gate. Deux transitions authentiques dans les fixtures; déterminisme, rejeu détaché, falsifications, noms interdits, refus d'écrasement. Aucun résultat anticipé.

## Limites
Archive structurelle des décisions, pas une copie des preuves brutes APP-059 ni un rejeu vivant historique ou actuel. Aucun chiffrement, signature d'archive ou confidentialité garantie. Les plans et reçus peuvent contenir des identifiants et métadonnées; aucune transmission externe. Empreintes externes réellement de confiance requises. Pas de preuve de fraîcheur, exclusivité distribuée, antirollback global, complétude indépendante, durabilité physique, snapshot atomique ou résistance à l'administrateur hostile. Aucune autorité d'exécution, de libération, de réinitialisation, d'admission native, fusion ou production. Conservation de la RoadMap centrale, Bureau, Guardian, AGENTIQUE-AI V1.1.0 et des preuves APP-062. Branche candidate distincte pour préserver le parent C20 et la PR #215.

APP063_IMPLEMENTATION=CANDIDATE_UNQUALIFIED
APP063_C20=PENDING
FORMAL_BUREAU_CERTIFICATION=NOT_CERTIFIED
R6F=IN_PROGRESS_UNCERTIFIED
R6G=LOCKED_BY_SEQUENCE
NATIVE_ADMISSION_GATES=12_UNMET
PRODUCTION=NOT_AUTHORIZED
MERGE=NONE
