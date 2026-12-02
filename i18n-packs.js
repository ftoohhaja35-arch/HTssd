function pack(keys, text) {
  const values = text.replace(/^\n/, "").replace(/\n$/, "").split("\n");
  if (values.length !== keys.length) {
    throw new Error(`Expected ${keys.length} translation lines, received ${values.length}`);
  }
  return Object.fromEntries(keys.map((key, index) => [key, values[index]]));
}

export function buildExtra(keys) {
  return {
    fr: pack(keys, `
HTS | Support technique et projets humanitaires
Portail de la société HTS pour le support technique, les systèmes d'exploitation et le suivi des projets humanitaires des organisations internationales.
Aller au contenu
Société HTS
Support technique et projets humanitaires
Un support technique clair, et un suivi plus précis des projets humanitaires
Nous réunissons l'exploitation de Linux, Windows, Odoo et des réseaux avec la gestion des projets humanitaires des organisations internationales dans un seul espace.
01
Systèmes d'exploitation
Linux et Windows : installation, mises à jour, pannes et droits des utilisateurs.
02
Odoo et réseaux
Exploitation de la plateforme Odoo, liaison des bureaux et stabilité de la connexion interne.
03
Projets humanitaires
Suivi des bailleurs et des organisations internationales, de l'état d'avancement et du pourcentage de progrès.
La configuration Supabase est requise avant l'enregistrement réel
Le site est en mode aperçu. Placez l'URL du projet et la clé publiable dans
, puis exécutez
depuis l'éditeur SQL. N'utilisez pas la clé secrète.
Une clé secrète n'est pas acceptée sur le site
Remplacez la valeur dans config.js par la clé publiable. Ne placez pas service_role ni une clé sb_secret sur une page publique.
Impossible de joindre la bibliothèque Supabase
Impossible de charger @supabase/supabase-js. Rechargez la page lorsque la connexion est disponible.
Espace de travail
Les enregistrements ci-dessous appartiennent à votre compte Supabase.
Connectez-vous pour voir vos enregistrements et créer des tickets, des projets et des fichiers.
Les données affichées sont un aperçu de la mise en page. Rien n'est enregistré tant que la configuration n'est pas terminée.
Tickets
Projets
Fichiers
Sections de l'espace de travail
Support technique et systèmes d'exploitation
Projets humanitaires et organisations
Stockage des données et des fichiers
Tickets de support
Créez un ticket, filtrez-le par état et priorité, ou triez par priorité intelligente.
Projets et organisations
Nom du projet, organisation ou bailleur, état, avancement et notes.
Fichiers
Les fichiers sont envoyés vers le compartiment privé hts-files, avec une limite de 50 Mo par fichier.
Connectez-vous pour enregistrer ces données.
Vous pouvez essayer le formulaire localement. L'enregistrement réel commence après la configuration de Supabase et la connexion.
Titre du ticket
Système
Priorité
Description
Ajouter un ticket
Nom du projet
Organisation / bailleur
État
Avancement
Notes
Ajouter un projet
Fichier
Choisir un fichier
Note
Envoyer le fichier
Budget
Bénéficiaires
facultatif
État
Priorité
Tous les états
Toutes les priorités
Tri
Plus récents
Priorité intelligente
Linux
Windows
Odoo
Réseaux
Autre
Ouvert
En cours
En attente
Résolu
Fermé
Basse
Moyenne
Haute
Urgente
Planification
Actif
En pause
Terminé
Aucun ticket correspondant.
Aucun projet correspondant.
Aucun fichier pour le moment.
Aucun résultat ne correspond à cette recherche.
Supprimer
Télécharger
Changer l'état du ticket
Changer l'état du projet
Aperçu
Connexion
Créer un compte
Fermer
La connexion est indisponible tant que les données Supabase ne sont pas ajoutées dans config.js. Vous pourrez ensuite créer un compte ou vous connecter avec l'e-mail et le mot de passe.
D'accord
Saisissez l'e-mail et le mot de passe pour ouvrir l'espace de travail.
Créez un compte avec l'e-mail et le mot de passe. Le projet peut demander de confirmer l'e-mail avant la connexion.
Compte créé. Si la confirmation par e-mail est activée, ouvrez le message puis connectez-vous.
E-mail
Mot de passe
Connexion
Créer le compte
Créer un compte
J'ai un compte
Connexion
Déconnexion
HTS — portail de support technique et de suivi des projets humanitaires et des organisations internationales.
Contact
Recherche intelligente
Rechercher dans les tickets, projets et fichiers…
Tickets
Projets
Fichiers
Recherche arabe normalisée et tolérante aux fautes, en arabe comme en alphabet latin, sur tous les enregistrements.
Arrière-plan
Réseau cosmique
Aurore émeraude
Nébuleuse royale
Mode épuré
Autres langues
Langue
Indicateurs opérationnels
Priorité, santé des projets, stockage et préparation — calculés dans le navigateur.
Les scores utilisent la gravité, l'état, l'âge par rapport au délai de service et la criticité du système. La santé du projet compare l'avancement au calendrier, détecte les blocages et équilibre le budget et les bénéficiaires. Aucun modèle externe n'est appelé.
Indice de préparation opérationnelle
Tickets par état
Tickets par priorité
Avancement moyen des projets
Résumé du stockage
La barre utilise un plafond de référence de 2 Go pour l'indice. La limite d'envoi reste de 50 Mo par fichier.
Fichiers
Utilisé
Aucune donnée
Prêt
Stable
À suivre
Critique
Charge ouverte
Délai dépassé
Les indicateurs utilisent vos tickets, projets et fichiers. Connectez-vous pour charger les enregistrements réels.
Priorité intelligente
Critique
Élevée
Moyenne
Faible
Délai dépassé
Gravité {severity} · état {status} · système {system} · temps {time}
Santé
Risque
Attendu {value} %
Risque élevé
Risque moyen
Risque faible
Le projet est sur la bonne voie. Maintenez le rythme actuel.
L'avancement devance le calendrier prévu. Tenez le rythme et documentez ce qui fonctionne.
L'avancement est en retard sur le calendrier prévu. Revoyez l'équipe, les blocages et le plan de livraison.
Projet à l'arrêt : peu de mouvement récent. Nommez le blocage et une date de reprise.
Projet en pause. Notez la raison et la condition de reprise.
Marqué terminé avec un avancement sous 90 %. Confirmez la clôture avant l'archivage.
Le budget est juste au regard du nombre de bénéficiaires. Vérifiez que les ressources couvrent l'engagement.
Le coût par bénéficiaire est élevé. Revoyez l'efficacité des dépenses.
Ajoutez le budget et le nombre de bénéficiaires pour inclure l'équilibre des ressources dans l'indice de santé.
Supprimer ce ticket ?
Supprimer ce projet ?
Supprimer ce fichier ?
Le ticket a été ajouté à l'aperçu local uniquement.
Ticket enregistré.
L'état a changé dans l'aperçu local uniquement.
État du ticket mis à jour.
Le ticket a été retiré de l'aperçu local.
Ticket supprimé.
Le projet a été ajouté à l'aperçu local uniquement.
Projet enregistré.
Le projet a été retiré de l'aperçu local.
Projet supprimé.
État du projet mis à jour.
Le fichier dépasse 50 Mo.
Le fichier a été ajouté à l'aperçu local et n'a pas été envoyé.
Fichier envoyé.
Le fichier a été retiré de l'aperçu local.
Fichier supprimé.
Le téléchargement est disponible après la configuration de Supabase et la connexion.
Le fichier n'est pas disponible.
Connexion réussie.
Compte créé et connexion effectuée.
Déconnexion effectuée.
Impossible de charger la bibliothèque Supabase. Vérifiez la connexion puis rechargez la page.
L'e-mail ou le mot de passe est incorrect.
Veuillez d'abord confirmer l'adresse e-mail.
Cet e-mail est déjà enregistré. Essayez de vous connecter.
Le mot de passe est trop court. Utilisez au moins 6 caractères.
Autorisation refusée. Vérifiez que supabase/schema.sql a été exécuté et que vous êtes connecté.
Impossible d'accéder au compartiment hts-files.
Impossible de joindre Supabase. Vérifiez l'adresse dans config.js.
L'opération a échoué. Vérifiez la configuration puis réessayez.
Saisissez le titre du ticket.
Saisissez la description du ticket.
Saisissez le nom du projet.
Saisissez l'organisation ou le bailleur.
Choisissez un fichier à envoyer.
Saisissez une adresse e-mail valide.
Saisissez un mot de passe d'au moins 6 caractères.
o
Ko
Mo
Go
`),
    es: pack(keys, `
HTS | Soporte técnico y proyectos humanitarios
Portal de la empresa HTS para soporte técnico, sistemas operativos y seguimiento de proyectos humanitarios de organizaciones internacionales.
Saltar al contenido
Empresa HTS
Soporte técnico y proyectos humanitarios
Soporte técnico claro y un seguimiento más preciso de los proyectos humanitarios
Reunimos la operación de Linux, Windows, Odoo y las redes con la gestión de proyectos humanitarios de organizaciones internacionales en un solo espacio.
01
Sistemas operativos
Linux y Windows: instalación, actualizaciones, fallos y permisos de usuario.
02
Odoo y redes
Operación de la plataforma Odoo, enlace de oficinas y estabilidad de la conexión interna.
03
Proyectos humanitarios
Seguimiento de donantes y organizaciones internacionales, del estado de ejecución y del avance.
La configuración de Supabase es necesaria antes de guardar de verdad
El sitio está en modo de vista previa. Coloque la URL del proyecto y la clave publicable en
, y luego ejecute
desde el editor SQL. No use la clave secreta.
No se acepta una clave secreta en el sitio
Sustituya el valor de config.js por la clave publicable. No ponga service_role ni una clave sb_secret en una página pública.
No se pudo conectar con la biblioteca de Supabase
No se pudo cargar @supabase/supabase-js. Recargue la página cuando haya conexión.
Espacio de trabajo
Los registros de abajo pertenecen a su cuenta de Supabase.
Inicie sesión para ver sus registros y crear tickets, proyectos y archivos.
Los datos mostrados son solo una vista previa del diseño. No se guarda nada hasta completar la configuración.
Tickets
Proyectos
Archivos
Secciones del espacio de trabajo
Soporte técnico y sistemas operativos
Proyectos humanitarios y organizaciones
Almacenamiento de datos y archivos
Tickets de soporte
Cree un ticket y luego fíltrelo por estado y prioridad, o ordénelo por prioridad inteligente.
Proyectos y organizaciones
Nombre del proyecto, organización o donante, estado, avance y notas.
Archivos
Los archivos se suben al depósito privado hts-files, con un límite de 50 MB por archivo.
Inicie sesión para guardar estos datos.
Puede probar el formulario en local. El guardado real empieza tras configurar Supabase e iniciar sesión.
Título del ticket
Sistema
Prioridad
Descripción
Añadir ticket
Nombre del proyecto
Organización / donante
Estado
Avance
Notas
Añadir proyecto
Archivo
Elegir un archivo
Nota
Subir archivo
Presupuesto
Personas beneficiarias
opcional
Estado
Prioridad
Todos los estados
Todas las prioridades
Orden
Más recientes
Prioridad inteligente
Linux
Windows
Odoo
Redes
Otro
Abierto
En curso
En espera
Resuelto
Cerrado
Baja
Media
Alta
Urgente
Planificación
Activo
En pausa
Completado
No hay tickets coincidentes.
No hay proyectos coincidentes.
Aún no hay archivos.
Ningún resultado coincide con esta búsqueda.
Eliminar
Descargar
Cambiar el estado del ticket
Cambiar el estado del proyecto
Vista previa
Entrar
Crear cuenta
Cerrar
El acceso no está disponible hasta que se añadan los datos de Supabase en config.js. Después podrá crear una cuenta o entrar con el correo y la contraseña.
De acuerdo
Escriba el correo y la contraseña para abrir el espacio de trabajo.
Cree una cuenta con el correo y la contraseña. El proyecto puede pedir confirmar el correo antes de entrar.
Cuenta creada. Si la confirmación por correo está activa, abra el mensaje y luego inicie sesión.
Correo electrónico
Contraseña
Entrar
Crear la cuenta
Crear cuenta
Ya tengo una cuenta
Entrar
Salir
HTS — portal de soporte técnico y seguimiento de proyectos humanitarios y organizaciones internacionales.
Contacto
Búsqueda inteligente
Busque en tickets, proyectos y archivos…
Tickets
Proyectos
Archivos
Búsqueda árabe normalizada y tolerante a errores, en árabe y en alfabeto latino, en todos los registros.
Fondo
Red cósmica
Aurora esmeralda
Nebulosa real
Modo despejado
Más idiomas
Idioma
Indicadores operativos
Prioridad, salud de los proyectos, almacenamiento y preparación, calculados en el navegador.
Las puntuaciones usan la gravedad, el estado, la antigüedad frente al plazo de servicio y la criticidad del sistema. La salud del proyecto compara el avance con el calendario, detecta estancamientos y equilibra presupuesto y personas beneficiarias. No se llama a ningún modelo externo.
Índice de preparación operativa
Tickets por estado
Tickets por prioridad
Avance medio de los proyectos
Resumen de almacenamiento
La barra usa un techo de referencia de 2 GB para el índice. El límite de subida sigue siendo 50 MB por archivo.
Archivos
Usado
Sin datos
Listo
Estable
Vigilar
Crítico
Carga abierta
Plazo vencido
Los indicadores usan sus tickets, proyectos y archivos. Inicie sesión para cargar los registros reales.
Prioridad inteligente
Crítico
Alto
Medio
Bajo
Plazo vencido
Gravedad {severity} · estado {status} · sistema {system} · tiempo {time}
Salud
Riesgo
Esperado {value}%
Riesgo alto
Riesgo medio
Riesgo bajo
El proyecto va por buen camino. Mantenga el ritmo actual.
El avance va por delante del calendario previsto. Sostenga el ritmo y documente lo que funciona.
El avance va por detrás del calendario previsto. Revise el equipo, los bloqueos y el plan de entrega.
Proyecto estancado: hay poco movimiento reciente. Nombre el bloqueo y una fecha de reanudación.
Proyecto en pausa. Anote el motivo y la condición para reanudarlo.
Marcado como completado con un avance inferior al 90 %. Confirme el cierre antes de archivarlo.
El presupuesto es escaso para el número de personas beneficiarias. Revise si los recursos cubren el compromiso.
El costo por persona beneficiaria es alto. Revise la eficiencia del gasto.
Añada el presupuesto y el número de personas beneficiarias para incluir el equilibrio de recursos en el índice de salud.
¿Eliminar este ticket?
¿Eliminar este proyecto?
¿Eliminar este archivo?
El ticket se añadió solo a la vista previa local.
Ticket guardado.
El estado cambió solo en la vista previa local.
Estado del ticket actualizado.
El ticket se quitó de la vista previa local.
Ticket eliminado.
El proyecto se añadió solo a la vista previa local.
Proyecto guardado.
El proyecto se quitó de la vista previa local.
Proyecto eliminado.
Estado del proyecto actualizado.
El archivo supera los 50 MB.
El archivo se añadió a la vista previa local y no se subió.
Archivo subido.
El archivo se quitó de la vista previa local.
Archivo eliminado.
La descarga está disponible después de configurar Supabase e iniciar sesión.
El archivo no está disponible.
Sesión iniciada.
Cuenta creada y sesión iniciada.
Sesión cerrada.
No se pudo cargar la biblioteca de Supabase. Compruebe la conexión y recargue la página.
El correo o la contraseña no son correctos.
Confirme primero el correo electrónico.
Este correo ya está registrado. Pruebe a iniciar sesión.
La contraseña es demasiado corta. Use al menos 6 caracteres.
Permiso denegado. Asegúrese de haber ejecutado supabase/schema.sql y de haber iniciado sesión.
No se pudo acceder al depósito hts-files.
No se pudo conectar con Supabase. Compruebe la dirección en config.js.
La operación falló. Compruebe la configuración e inténtelo de nuevo.
Escriba el título del ticket.
Escriba la descripción del ticket.
Escriba el nombre del proyecto.
Escriba la organización o el donante.
Elija un archivo para subir.
Escriba un correo electrónico válido.
Escriba una contraseña de al menos 6 caracteres.
B
KB
MB
GB
`),
    de: pack(keys, `
HTS | Technischer Support und humanitäre Projekte
Portal der Firma HTS für technischen Support, Betriebssysteme und die Betreuung humanitärer Projekte internationaler Organisationen.
Zum Inhalt springen
Firma HTS
Technischer Support und humanitäre Projekte
Klarer technischer Support und eine genauere Betreuung humanitärer Projekte
Wir verbinden den Betrieb von Linux, Windows, Odoo und Netzwerken mit der Verwaltung humanitärer Projekte internationaler Organisationen in einem Arbeitsbereich.
01
Betriebssysteme
Linux und Windows: Installation, Updates, Störungen und Benutzerrechte.
02
Odoo und Netzwerke
Betrieb der Odoo-Plattform, Verbindung der Büros und stabile interne Konnektivität.
03
Humanitäre Projekte
Nachverfolgung von Gebern und internationalen Organisationen, Umsetzungsstand und Fortschritt.
Supabase muss eingerichtet sein, bevor wirklich gespeichert wird
Die Website ist im Vorschaumodus. Tragen Sie die Projekt-URL und den veröffentlichbaren Schlüssel in
ein und führen Sie dann
im SQL-Editor aus. Verwenden Sie nicht den geheimen Schlüssel.
Ein geheimer Schlüssel ist auf der Website nicht zulässig
Ersetzen Sie den Wert in config.js durch den veröffentlichbaren Schlüssel. Legen Sie service_role oder einen sb_secret-Schlüssel nicht auf eine öffentliche Seite.
Die Supabase-Bibliothek war nicht erreichbar
@supabase/supabase-js konnte nicht geladen werden. Laden Sie die Seite neu, sobald eine Verbindung besteht.
Arbeitsbereich
Die Einträge unten gehören zu Ihrem Supabase-Konto.
Melden Sie sich an, um Ihre Einträge zu sehen und Tickets, Projekte und Dateien anzulegen.
Die angezeigten Daten sind nur eine Vorschau des Layouts. Es wird nichts gespeichert, bis die Einrichtung abgeschlossen ist.
Tickets
Projekte
Dateien
Bereiche des Arbeitsbereichs
Technischer Support und Betriebssysteme
Humanitäre Projekte und Organisationen
Daten- und Dateispeicher
Support-Tickets
Legen Sie ein Ticket an und filtern Sie es nach Status und Priorität oder sortieren Sie nach intelligenter Priorität.
Projekte und Organisationen
Projektname, Organisation oder Geber, Status, Fortschritt und Notizen.
Dateien
Dateien werden in den privaten Behälter hts-files hochgeladen, mit einem Limit von 50 MB pro Datei.
Melden Sie sich an, um diese Daten zu speichern.
Sie können das Formular lokal ausprobieren. Das echte Speichern beginnt nach der Supabase-Einrichtung und der Anmeldung.
Tickettitel
System
Priorität
Beschreibung
Ticket hinzufügen
Projektname
Organisation / Geber
Status
Fortschritt
Notizen
Projekt hinzufügen
Datei
Datei auswählen
Notiz
Datei hochladen
Budget
Begünstigte
optional
Status
Priorität
Alle Status
Alle Prioritäten
Sortierung
Neueste
Intelligente Priorität
Linux
Windows
Odoo
Netzwerke
Sonstiges
Offen
In Bearbeitung
Wartend
Gelöst
Geschlossen
Niedrig
Mittel
Hoch
Dringend
Planung
Aktiv
Pausiert
Abgeschlossen
Keine passenden Tickets.
Keine passenden Projekte.
Noch keine Dateien.
Keine Ergebnisse für diese Suche.
Löschen
Herunterladen
Ticketstatus ändern
Projektstatus ändern
Vorschau
Anmelden
Konto erstellen
Schließen
Die Anmeldung ist nicht verfügbar, bis die Supabase-Daten in config.js eingetragen sind. Danach können Sie ein Konto erstellen oder sich mit E-Mail und Passwort anmelden.
In Ordnung
Geben Sie E-Mail und Passwort ein, um den Arbeitsbereich zu öffnen.
Erstellen Sie ein Konto mit E-Mail und Passwort. Das Projekt kann eine Bestätigung der E-Mail verlangen, bevor Sie sich anmelden.
Konto erstellt. Wenn die E-Mail-Bestätigung aktiv ist, öffnen Sie die Nachricht und melden Sie sich dann an.
E-Mail
Passwort
Anmelden
Konto erstellen
Konto erstellen
Ich habe ein Konto
Anmelden
Abmelden
HTS — Portal für technischen Support und die Betreuung humanitärer Projekte und internationaler Organisationen.
Kontakt
Intelligente Suche
Tickets, Projekte und Dateien durchsuchen…
Tickets
Projekte
Dateien
Normalisierte arabische Suche mit Tippfehlertoleranz in arabischer und lateinischer Schrift über alle Einträge.
Hintergrund
Kosmisches Netz
Smaragd-Aurora
Königlicher Nebel
Klarer Fokus
Weitere Sprachen
Sprache
Operative Kennzahlen
Priorität, Projektgesundheit, Speicher und Bereitschaft — im Browser berechnet.
Die Werte nutzen Schwere, Status, Alter gegenüber dem Servicefenster und die Kritikalität des Systems. Die Projektgesundheit vergleicht den Fortschritt mit dem Zeitplan, erkennt Stillstand und setzt Budget und Begünstigte ins Verhältnis. Es wird kein externes Modell aufgerufen.
Index der operativen Bereitschaft
Tickets nach Status
Tickets nach Priorität
Durchschnittlicher Projektfortschritt
Speicherübersicht
Der Balken nutzt eine Referenzgrenze von 2 GB für den Index. Das Upload-Limit bleibt 50 MB pro Datei.
Dateien
Belegt
Keine Daten
Bereit
Stabil
Beobachten
Kritisch
Offene Last
Frist überschritten
Die Kennzahlen nutzen Ihre Tickets, Projekte und Dateien. Melden Sie sich an, um die echten Einträge zu laden.
Intelligente Priorität
Kritisch
Hoch
Mittel
Niedrig
Frist überschritten
Schwere {severity} · Status {status} · System {system} · Zeit {time}
Gesundheit
Risiko
Erwartet {value} %
Hohes Risiko
Mittleres Risiko
Niedriges Risiko
Das Projekt liegt im Plan. Halten Sie das aktuelle Tempo.
Der Fortschritt liegt vor dem erwarteten Zeitplan. Halten Sie das Tempo und dokumentieren Sie, was funktioniert.
Der Fortschritt liegt hinter dem erwarteten Zeitplan. Prüfen Sie Personal, Blockaden und den Lieferplan.
Projekt ins Stocken geraten: wenig Bewegung in letzter Zeit. Benennen Sie die Blockade und ein Datum für den Neustart.
Projekt pausiert. Notieren Sie den Grund und die Bedingung für die Fortsetzung.
Als abgeschlossen markiert, der Fortschritt liegt unter 90 %. Bestätigen Sie den Abschluss vor dem Archivieren.
Das Budget ist knapp für die Zahl der Begünstigten. Prüfen Sie, ob die Mittel die Zusage decken.
Die Kosten je Begünstigtem sind hoch. Prüfen Sie die Ausgabeneffizienz.
Ergänzen Sie Budget und Zahl der Begünstigten, damit das Ressourcengleichgewicht in den Gesundheitsindex eingeht.
Dieses Ticket löschen?
Dieses Projekt löschen?
Diese Datei löschen?
Das Ticket wurde nur zur lokalen Vorschau hinzugefügt.
Ticket gespeichert.
Der Status wurde nur in der lokalen Vorschau geändert.
Ticketstatus aktualisiert.
Das Ticket wurde aus der lokalen Vorschau entfernt.
Ticket gelöscht.
Das Projekt wurde nur zur lokalen Vorschau hinzugefügt.
Projekt gespeichert.
Das Projekt wurde aus der lokalen Vorschau entfernt.
Projekt gelöscht.
Projektstatus aktualisiert.
Die Datei ist größer als 50 MB.
Die Datei wurde zur lokalen Vorschau hinzugefügt und nicht hochgeladen.
Datei hochgeladen.
Die Datei wurde aus der lokalen Vorschau entfernt.
Datei gelöscht.
Das Herunterladen ist möglich, nachdem Supabase eingerichtet ist und Sie angemeldet sind.
Die Datei ist nicht verfügbar.
Angemeldet.
Konto erstellt und angemeldet.
Abgemeldet.
Die Supabase-Bibliothek konnte nicht geladen werden. Prüfen Sie die Verbindung und laden Sie die Seite neu.
E-Mail oder Passwort ist falsch.
Bestätigen Sie zuerst die E-Mail-Adresse.
Diese E-Mail ist bereits registriert. Versuchen Sie, sich anzumelden.
Das Passwort ist zu kurz. Verwenden Sie mindestens 6 Zeichen.
Zugriff verweigert. Stellen Sie sicher, dass supabase/schema.sql ausgeführt wurde und Sie angemeldet sind.
Der Behälter hts-files war nicht erreichbar.
Supabase war nicht erreichbar. Prüfen Sie die Adresse in config.js.
Der Vorgang ist fehlgeschlagen. Prüfen Sie die Einrichtung und versuchen Sie es erneut.
Geben Sie einen Tickettitel ein.
Geben Sie eine Ticketbeschreibung ein.
Geben Sie einen Projektnamen ein.
Geben Sie die Organisation oder den Geber ein.
Wählen Sie eine Datei zum Hochladen.
Geben Sie eine gültige E-Mail-Adresse ein.
Geben Sie ein Passwort mit mindestens 6 Zeichen ein.
B
KB
MB
GB
`),
    tr: pack(keys, `
HTS | Teknik destek ve insani projeler
Uluslararası kuruluşların insani projeleri, teknik destek ve işletim sistemleri için HTS şirket portalı.
İçeriğe geç
HTS Şirketi
Teknik destek ve insani projeler
Açık teknik destek ve insani projelerin daha yakından izlenmesi
Linux, Windows, Odoo ve ağ işletimini, uluslararası kuruluşların insani proje yönetimiyle tek bir çalışma alanında buluşturuyoruz.
01
İşletim sistemleri
Linux ve Windows: kurulum, güncellemeler, arızalar ve kullanıcı yetkileri.
02
Odoo ve ağlar
Odoo platformunun işletimi, ofislerin bağlanması ve iç bağlantının kararlılığı.
03
İnsani projeler
Bağışçıların ve uluslararası kuruluşların, uygulama durumunun ve ilerlemenin izlenmesi.
Gerçek kayıt için Supabase kurulumu gerekir
Site önizleme modunda. Proje adresini ve yayımlanabilir anahtarı şuraya yazın
, ardından şunu çalıştırın
SQL düzenleyicisinden. Gizli anahtarı kullanmayın.
Gizli anahtar sitede kabul edilmez
config.js içindeki değeri yayımlanabilir anahtarla değiştirin. Herkese açık bir sayfaya service_role veya sb_secret anahtarı koymayın.
Supabase kitaplığına ulaşılamadı
@supabase/supabase-js yüklenemedi. Bağlantı hazır olunca sayfayı yenileyin.
Çalışma alanı
Aşağıdaki kayıtlar Supabase hesabınıza aittir.
Kayıtlarınızı görmek ve bilet, proje, dosya oluşturmak için giriş yapın.
Görünen veriler yalnızca yerleşim önizlemesidir. Kurulum tamamlanmadan hiçbir şey kaydedilmez.
Biletler
Projeler
Dosyalar
Çalışma alanı bölümleri
Teknik destek ve işletim sistemleri
İnsani projeler ve kuruluşlar
Veri ve dosya depolama
Destek biletleri
Bir bilet oluşturun, duruma ve önceliğe göre süzün veya akıllı önceliğe göre sıralayın.
Projeler ve kuruluşlar
Proje adı, kuruluş veya bağışçı, durum, ilerleme ve notlar.
Dosyalar
Dosyalar özel hts-files kovasına yüklenir. Dosya başına sınır 50 MB.
Bu verileri kaydetmek için giriş yapın.
Formu yerelde deneyebilirsiniz. Gerçek kayıt, Supabase kurulup giriş yapıldıktan sonra başlar.
Bilet başlığı
Sistem
Öncelik
Açıklama
Bilet ekle
Proje adı
Kuruluş / bağışçı
Durum
İlerleme
Notlar
Proje ekle
Dosya
Dosya seç
Not
Dosyayı yükle
Bütçe
Faydalanıcılar
isteğe bağlı
Durum
Öncelik
Tüm durumlar
Tüm öncelikler
Sıralama
En yeni
Akıllı öncelik
Linux
Windows
Odoo
Ağlar
Diğer
Açık
İşleniyor
Beklemede
Çözüldü
Kapalı
Düşük
Orta
Yüksek
Acil
Planlama
Etkin
Duraklatıldı
Tamamlandı
Eşleşen bilet yok.
Eşleşen proje yok.
Henüz dosya yok.
Bu aramayla eşleşen sonuç yok.
Sil
İndir
Bilet durumunu değiştir
Proje durumunu değiştir
Önizleme
Giriş
Hesap oluştur
Kapat
config.js içine Supabase bilgileri eklenene kadar giriş kullanılamaz. Ardından hesap oluşturabilir veya e-posta ve parolayla giriş yapabilirsiniz.
Tamam
Çalışma alanını açmak için e-posta ve parolayı girin.
E-posta ve parolayla bir hesap oluşturun. Proje, girişten önce e-postayı doğrulamanızı isteyebilir.
Hesap oluşturuldu. E-posta doğrulaması açıksa iletiyi açın, sonra giriş yapın.
E-posta
Parola
Giriş
Hesabı oluştur
Hesap oluştur
Hesabım var
Giriş
Çıkış
HTS — teknik destek ile insani projelerin ve uluslararası kuruluşların izlenmesi için portal.
İletişim
Akıllı arama
Bilet, proje ve dosyalarda ara…
Biletler
Projeler
Dosyalar
Arapça normalleştirilmiş, yazım hatalarına dayanıklı arama; Arapça ve Latin yazıyla tüm kayıtlarda.
Arka plan
Kozmik ağ
Zümrüt kutup ışığı
Kraliyet bulutsusu
Sade odak
Diğer diller
Dil
Operasyon göstergeleri
Öncelik, proje sağlığı, depolama ve hazırlık — tarayıcıda hesaplanır.
Puanlar şiddet, durum, hizmet penceresine göre yaş ve sistem kritikliğini kullanır. Proje sağlığı ilerlemeyi takvimle karşılaştırır, tıkanmayı saptar ve bütçeyi faydalanıcılarla dengeler. Dış bir model çağrılmaz.
Operasyonel hazırlık endeksi
Duruma göre biletler
Önceliğe göre biletler
Ortalama proje tamamlanması
Depolama özeti
Çubuk, endeks için 2 GB referans tavanı kullanır. Yükleme sınırı dosya başına 50 MB olarak kalır.
Dosyalar
Kullanılan
Veri yok
Hazır
İstikrarlı
İzle
Kritik
Açık yük
Süre aşıldı
Göstergeler biletlerinizi, projelerinizi ve dosyalarınızı kullanır. Canlı kayıtlar için giriş yapın.
Akıllı öncelik
Kritik
Yüksek
Orta
Düşük
Süre aşıldı
Şiddet {severity} · durum {status} · sistem {system} · süre {time}
Sağlık
Risk
Beklenen %{value}
Yüksek risk
Orta risk
Düşük risk
Proje yolunda. Mevcut tempoyu koruyun.
İlerleme beklenen takvimin önünde. Tempoyu koruyun ve işe yarayanı belgeleyin.
İlerleme beklenen takvimin gerisinde. Ekibi, engelleri ve teslim planını gözden geçirin.
Proje tıkandı: son dönemde az hareket var. Engeli ve yeniden başlama tarihini belirleyin.
Proje duraklatıldı. Nedeni ve sürdürme koşulunu kaydedin.
İlerleme yüzde 90ın altındayken tamamlandı olarak işaretlendi. Arşivlemeden önce kapanışı doğrulayın.
Bütçe, faydalanıcı sayısına göre dar. Kaynakların taahhüdü karşılayıp karşılamadığını gözden geçirin.
Faydalanıcı başına maliyet yüksek. Harcama verimliliğini gözden geçirin.
Kaynak dengesinin sağlık endeksine girmesi için bütçeyi ve faydalanıcı sayısını ekleyin.
Bu bilet silinsin mi?
Bu proje silinsin mi?
Bu dosya silinsin mi?
Bilet yalnızca yerel önizlemeye eklendi.
Bilet kaydedildi.
Durum yalnızca yerel önizlemede değişti.
Bilet durumu güncellendi.
Bilet yerel önizlemeden kaldırıldı.
Bilet silindi.
Proje yalnızca yerel önizlemeye eklendi.
Proje kaydedildi.
Proje yerel önizlemeden kaldırıldı.
Proje silindi.
Proje durumu güncellendi.
Dosya 50 MB sınırını aşıyor.
Dosya yerel önizlemeye eklendi ve yüklenmedi.
Dosya yüklendi.
Dosya yerel önizlemeden kaldırıldı.
Dosya silindi.
İndirme, Supabase kurulup giriş yapıldıktan sonra kullanılabilir.
Dosya kullanılamıyor.
Giriş yapıldı.
Hesap oluşturuldu ve giriş yapıldı.
Çıkış yapıldı.
Supabase kitaplığı yüklenemedi. Bağlantıyı kontrol edip sayfayı yenileyin.
E-posta veya parola hatalı.
Önce e-posta adresini doğrulayın.
Bu e-posta zaten kayıtlı. Giriş yapmayı deneyin.
Parola çok kısa. En az 6 karakter kullanın.
İzin yok. supabase/schema.sql uygulandığından ve giriş yaptığınızdan emin olun.
hts-files kovasına ulaşılamadı.
Supabase hizmetine ulaşılamadı. config.js içindeki adresi kontrol edin.
İşlem başarısız oldu. Kurulumu kontrol edip yeniden deneyin.
Bilet başlığını girin.
Bilet açıklamasını girin.
Proje adını girin.
Kuruluşu veya bağışçıyı girin.
Yüklenecek bir dosya seçin.
Geçerli bir e-posta adresi girin.
En az 6 karakterlik bir parola girin.
B
KB
MB
GB
`),
    zh: pack(keys, `
HTS | 技术支持与人道项目
HTS 公司门户，用于技术支持、操作系统，以及国际组织人道项目的跟踪管理。
跳到正文
HTS 公司
技术支持与人道项目
清晰的技术支持，更准确地跟进人道项目
我们把 Linux、Windows、Odoo 与网络运维，和国际组织的人道项目管理放在同一个工作区。
01
操作系统
Linux 与 Windows：安装、更新、故障和用户权限。
02
Odoo 与网络
运行 Odoo 平台、连接各办公室，并保持内部连接稳定。
03
人道项目
跟踪捐赠方与国际组织、执行状态和进度。
真正保存之前需要完成 Supabase 设置
网站目前处于预览模式。请把项目地址和可发布密钥填入
，然后执行
（在 SQL 编辑器中）。不要使用机密密钥。
网站不接受机密密钥
请把 config.js 中的值换成可发布密钥。不要把 service_role 或 sb_secret 密钥放在公开页面上。
无法连接 Supabase 库
无法加载 @supabase/supabase-js。连接可用后请重新加载页面。
工作区
下面的记录属于您的 Supabase 账户。
请登录以查看记录，并创建工单、项目和文件。
当前数据只是版式预览。设置完成之前不会保存。
工单
项目
文件
工作区栏目
技术支持与操作系统
人道项目与组织
数据与文件存储
支持工单
创建工单，然后按状态和优先级筛选，或按智能优先级排序。
项目与组织
项目名称、组织或捐赠方、状态、进度和备注。
文件
文件上传到私有存储桶 hts-files，每个文件上限 50 MB。
请登录以保存这些数据。
您可以在本地试用表单。真正的保存会在配置 Supabase 并登录后开始。
工单标题
系统
优先级
描述
添加工单
项目名称
组织 / 捐赠方
状态
进度
备注
添加项目
文件
选择文件
备注
上传文件
预算
受益人数
可选
状态
优先级
全部状态
全部优先级
排序
最新
智能优先级
Linux
Windows
Odoo
网络
其他
未处理
处理中
等待中
已解决
已关闭
低
中
高
紧急
规划
进行中
已暂停
已完成
没有匹配的工单。
没有匹配的项目。
还没有文件。
没有与此搜索匹配的结果。
删除
下载
更改工单状态
更改项目状态
预览
登录
创建账户
关闭
在 config.js 中添加 Supabase 信息之前无法登录。之后可以用邮箱和密码创建账户或登录。
好的
输入邮箱和密码以打开工作区。
用邮箱和密码创建账户。项目可能会要求先确认邮箱再登录。
账户已创建。如果开启了邮箱确认，请打开邮件后再登录。
电子邮箱
密码
登录
创建账户
创建账户
我已有账户
登录
退出
HTS — 技术支持以及人道项目与国际组织跟踪门户。
联系
智能搜索
搜索工单、项目和文件…
工单
项目
文件
规范化阿拉伯语搜索，并容忍阿拉伯语和拉丁字母中的拼写误差，覆盖全部记录。
背景
技术星网
翡翠极光
皇家星云
清爽专注
更多语言
语言
运营指标
优先级、项目健康、存储和就绪度 — 在浏览器中计算。
分数依据严重程度、状态、相对服务时限的存续时间以及系统关键性。项目健康把进度与时间表对比，识别停滞，并平衡预算与受益人。不会调用任何外部模型。
运营就绪指数
按状态分布的工单
按优先级分布的工单
项目平均完成率
存储摘要
进度条使用 2 GB 的参考上限来计算指数。每个文件的上传限制仍为 50 MB。
文件
已用
无数据
就绪
稳定
关注
危急
未关闭负荷
已超期
指标使用您的工单、项目和文件。登录后加载实时记录。
智能优先级
危急
高
中
低
已超期
严重度 {severity} · 状态 {status} · 系统 {system} · 时间 {time}
健康
风险
预期 {value}%
高风险
中等风险
低风险
项目在轨道上。请保持当前推进节奏。
进度超前于预期时间表。保持节奏，并记录有效的做法。
进度落后于预期时间表。请检查人员、阻碍和交付计划。
项目停滞：近期几乎没有进展。请写明阻碍和重启日期。
项目已暂停。请记录原因和恢复条件。
已标为完成，但进度低于 90%。归档前请确认结项。
相对受益人数，预算偏紧。请检查资源是否覆盖承诺。
每位受益人的成本偏高。请检查支出效率。
请补充预算和受益人数，以便把资源平衡计入健康指数。
删除这张工单？
删除这个项目？
删除这个文件？
工单只加入了本地预览。
工单已保存。
状态只在本地预览中更改。
工单状态已更新。
工单已从本地预览中删除。
工单已删除。
项目只加入了本地预览。
项目已保存。
项目已从本地预览中删除。
项目已删除。
项目状态已更新。
文件超过 50 MB。
文件已加入本地预览，并未上传。
文件已上传。
文件已从本地预览中删除。
文件已删除。
配置 Supabase 并登录后即可下载。
文件不可用。
已登录。
账户已创建并已登录。
已退出。
无法加载 Supabase 库。请检查连接并重新加载页面。
邮箱或密码不正确。
请先确认电子邮箱。
该邮箱已注册。请尝试登录。
密码太短。请至少使用 6 个字符。
没有权限。请确认已执行 supabase/schema.sql 并且您已登录。
无法访问 hts-files 存储桶。
无法连接 Supabase。请检查 config.js 中的地址。
操作失败。请检查设置后重试。
请输入工单标题。
请输入工单描述。
请输入项目名称。
请输入组织或捐赠方。
请选择要上传的文件。
请输入有效的电子邮箱。
请输入至少 6 个字符的密码。
B
KB
MB
GB
`),
    sw: pack(keys, `
HTS | Msaada wa kiufundi na miradi ya kibinadamu
Tovuti ya kampuni ya HTS kwa msaada wa kiufundi, mifumo ya uendeshaji, na ufuatiliaji wa miradi ya kibinadamu ya mashirika ya kimataifa.
Ruka hadi maudhui
Kampuni ya HTS
Msaada wa kiufundi na miradi ya kibinadamu
Msaada wa kiufundi ulio wazi, na ufuatiliaji sahihi zaidi wa miradi ya kibinadamu
Tunaunganisha uendeshaji wa Linux, Windows, Odoo na mitandao na usimamizi wa miradi ya kibinadamu ya mashirika ya kimataifa katika eneo moja la kazi.
01
Mifumo ya uendeshaji
Linux na Windows: usakinishaji, masasisho, hitilafu na ruhusa za watumiaji.
02
Odoo na mitandao
Kuendesha jukwaa la Odoo, kuunganisha ofisi, na kudumisha muunganiko wa ndani.
03
Miradi ya kibinadamu
Kufuatilia wafadhili na mashirika ya kimataifa, hali ya utekelezaji, na maendeleo.
Usanidi wa Supabase unahitajika kabla ya kuhifadhi kwa kweli
Tovuti iko katika hali ya onyesho. Weka anwani ya mradi na ufunguo unaoweza kuchapishwa kwenye
, kisha tekeleza
kutoka kwenye kihariri cha SQL. Usitumie ufunguo wa siri.
Ufunguo wa siri haukubaliki kwenye tovuti
Badilisha thamani katika config.js kwa ufunguo unaoweza kuchapishwa. Usiweke service_role wala ufunguo wa sb_secret kwenye ukurasa wa umma.
Haikuweza kufikia maktaba ya Supabase
Haikuweza kupakia @supabase/supabase-js. Pakia upya ukurasa muunganiko utakapopatikana.
Eneo la kazi
Rekodi hapa chini ni za akaunti yako ya Supabase.
Ingia ili kuona rekodi zako na kuunda tiketi, miradi na faili.
Data inayoonekana ni onyesho la mpangilio tu. Hakuna kinachohifadhiwa hadi usanidi ukamilike.
Tiketi
Miradi
Faili
Sehemu za eneo la kazi
Msaada wa kiufundi na mifumo ya uendeshaji
Miradi ya kibinadamu na mashirika
Hifadhi ya data na faili
Tiketi za msaada
Unda tiketi, kisha chuja kwa hali na kipaumbele, au panga kwa kipaumbele mahiri.
Miradi na mashirika
Jina la mradi, shirika au mfadhili, hali, maendeleo na maelezo.
Faili
Faili hupakiwa kwenye ndoo ya faragha ya hts-files, kikomo cha MB 50 kwa kila faili.
Ingia ili kuhifadhi data hii.
Unaweza kujaribu fomu kienyeji. Uhifadhi halisi huanza baada ya kusanidi Supabase na kuingia.
Kichwa cha tiketi
Mfumo
Kipaumbele
Maelezo
Ongeza tiketi
Jina la mradi
Shirika / mfadhili
Hali
Maendeleo
Maelezo
Ongeza mradi
Faili
Chagua faili
Maelezo
Pakia faili
Bajeti
Walengwa
si lazima
Hali
Kipaumbele
Hali zote
Vipaumbele vyote
Mpangilio
Mpya zaidi
Kipaumbele mahiri
Linux
Windows
Odoo
Mitandao
Nyingine
Wazi
Inaendelea
Inasubiri
Imetatuliwa
Imefungwa
Chini
Wastani
Juu
Ya dharura
Mipango
Hai
Imesitishwa
Imekamilika
Hakuna tiketi zinazolingana.
Hakuna miradi inayolingana.
Bado hakuna faili.
Hakuna matokeo yanayolingana na utafutaji huu.
Futa
Pakua
Badilisha hali ya tiketi
Badilisha hali ya mradi
Onyesho
Ingia
Fungua akaunti
Funga
Kuingia hakupatikani hadi maelezo ya Supabase yaongezwe kwenye config.js. Kisha unaweza kufungua akaunti au kuingia kwa barua pepe na nenosiri.
Sawa
Weka barua pepe na nenosiri ili kufungua eneo la kazi.
Fungua akaunti kwa barua pepe na nenosiri. Mradi unaweza kuomba uthibitishe barua pepe kabla ya kuingia.
Akaunti imeundwa. Ikiwa uthibitishaji wa barua pepe umewashwa, fungua ujumbe kisha ingia.
Barua pepe
Nenosiri
Ingia
Fungua akaunti
Fungua akaunti
Nina akaunti
Ingia
Toka
HTS — lango la msaada wa kiufundi na ufuatiliaji wa miradi ya kibinadamu na mashirika ya kimataifa.
Mawasiliano
Utafutaji mahiri
Tafuta tiketi, miradi na faili…
Tiketi
Miradi
Faili
Utafutaji wa Kiarabu uliosawazishwa na unaostahimili makosa ya tahajia, kwa Kiarabu na herufi za Kilatini, kwenye rekodi zote.
Mandhari
Mtandao wa ulimwengu
Mwanga wa zumaridi
Nebula ya kifalme
Hali safi
Lugha nyingine
Lugha
Viashiria vya uendeshaji
Kipaumbele, afya ya miradi, hifadhi na utayari — vinahesabiwa kwenye kivinjari.
Alama hutumia uzito, hali, umri dhidi ya dirisha la huduma, na umuhimu wa mfumo. Afya ya mradi inalinganisha maendeleo na ratiba, hugundua kusimama, na kusawazisha bajeti na walengwa. Hakuna modeli ya nje inayoitwa.
Kiashiria cha utayari wa uendeshaji
Tiketi kwa hali
Tiketi kwa kipaumbele
Wastani wa ukamilishaji wa miradi
Muhtasari wa hifadhi
Upau unatumia dari ya rejeleo ya GB 2 kwa kiashiria. Kikomo cha upakiaji kinabaki MB 50 kwa kila faili.
Faili
Imetumika
Hakuna data
Tayari
Imara
Fuatilia
Hatari
Mzigo wazi
Muda umepita
Viashiria vinatumia tiketi, miradi na faili zako. Ingia ili kupakia rekodi halisi.
Kipaumbele mahiri
Hatari
Juu
Wastani
Chini
Muda umepita
Uzito {severity} · hali {status} · mfumo {system} · muda {time}
Afya
Hatari
Inayotarajiwa {value}%
Hatari kubwa
Hatari ya wastani
Hatari ndogo
Mradi uko sawa. Dumisha kasi ya sasa.
Maendeleo yako mbele ya ratiba inayotarajiwa. Dumisha kasi na andika kinachofanya kazi.
Maendeleo yako nyuma ya ratiba inayotarajiwa. Kagua timu, vizuizi na mpango wa utoaji.
Mradi umesimama: kuna mwendo mdogo wa hivi karibuni. Taja kizuizi na tarehe ya kuanzisha upya.
Mradi umesitishwa. Andika sababu na sharti la kuendelea.
Umewekwa alama kuwa umekamilika ilhali maendeleo ni chini ya asilimia 90. Thibitisha kufungwa kabla ya kuhifadhi kumbukumbu.
Bajeti ni ndogo kwa idadi ya walengwa. Kagua kama rasilimali zinatosha ahadi.
Gharama kwa kila mlengwa ni kubwa. Kagua ufanisi wa matumizi.
Ongeza bajeti na idadi ya walengwa ili usawa wa rasilimali uingie kwenye kiashiria cha afya.
Futa tiketi hii?
Futa mradi huu?
Futa faili hii?
Tiketi iliongezwa kwenye onyesho la kienyeji tu.
Tiketi imehifadhiwa.
Hali ilibadilika kwenye onyesho la kienyeji tu.
Hali ya tiketi imesasishwa.
Tiketi imeondolewa kwenye onyesho la kienyeji.
Tiketi imefutwa.
Mradi uliongezwa kwenye onyesho la kienyeji tu.
Mradi umehifadhiwa.
Mradi umeondolewa kwenye onyesho la kienyeji.
Mradi umefutwa.
Hali ya mradi imesasishwa.
Faili inazidi MB 50.
Faili iliongezwa kwenye onyesho la kienyeji na haikupakiwa.
Faili imepakiwa.
Faili imeondolewa kwenye onyesho la kienyeji.
Faili imefutwa.
Upakuaji unapatikana baada ya kusanidi Supabase na kuingia.
Faili haipatikani.
Umeingia.
Akaunti imeundwa na umeingia.
Umetoka.
Haikuweza kupakia maktaba ya Supabase. Angalia muunganiko kisha pakia upya ukurasa.
Barua pepe au nenosiri si sahihi.
Tafadhali thibitisha barua pepe kwanza.
Barua pepe hii tayari imesajiliwa. Jaribu kuingia.
Nenosiri ni fupi sana. Tumia angalau herufi 6.
Hamna ruhusa. Hakikisha supabase/schema.sql imetekelezwa na umeingia.
Haikuweza kufikia ndoo ya hts-files.
Haikuweza kuungana na Supabase. Angalia anwani katika config.js.
Operesheni imeshindwa. Angalia usanidi kisha ujaribu tena.
Weka kichwa cha tiketi.
Weka maelezo ya tiketi.
Weka jina la mradi.
Weka shirika au mfadhili.
Chagua faili ya kupakia.
Weka barua pepe halali.
Weka nenosiri la angalau herufi 6.
B
KB
MB
GB
`),
    ru: pack(keys, `
HTS | Техническая поддержка и гуманитарные проекты
Портал компании HTS для технической поддержки, операционных систем и сопровождения гуманитарных проектов международных организаций.
Перейти к содержанию
Компания HTS
Техническая поддержка и гуманитарные проекты
Понятная техническая поддержка и более точное сопровождение гуманитарных проектов
Мы объединяем эксплуатацию Linux, Windows, Odoo и сетей с управлением гуманитарными проектами международных организаций в одном рабочем пространстве.
01
Операционные системы
Linux и Windows: установка, обновления, сбои и права пользователей.
02
Odoo и сети
Работа платформы Odoo, связь офисов и устойчивость внутреннего подключения.
03
Гуманитарные проекты
Сопровождение доноров и международных организаций, статуса выполнения и прогресса.
Перед настоящей записью нужна настройка Supabase
Сайт в режиме предпросмотра. Укажите адрес проекта и публикуемый ключ в
, затем выполните
в редакторе SQL. Не используйте секретный ключ.
Секретный ключ на сайте недопустим
Замените значение в config.js на публикуемый ключ. Не помещайте service_role или ключ sb_secret на общедоступную страницу.
Не удалось связаться с библиотекой Supabase
Не удалось загрузить @supabase/supabase-js. Обновите страницу, когда соединение будет доступно.
Рабочее пространство
Записи ниже принадлежат вашей учётной записи Supabase.
Войдите, чтобы видеть свои записи и создавать заявки, проекты и файлы.
Показанные данные — только предпросмотр оформления. Ничего не сохранится, пока настройка не завершена.
Заявки
Проекты
Файлы
Разделы рабочего пространства
Техническая поддержка и операционные системы
Гуманитарные проекты и организации
Хранение данных и файлов
Заявки поддержки
Создайте заявку, затем отфильтруйте её по состоянию и приоритету или отсортируйте по умному приоритету.
Проекты и организации
Название проекта, организация или донор, состояние, прогресс и заметки.
Файлы
Файлы загружаются в закрытое хранилище hts-files, предел 50 МБ на файл.
Войдите, чтобы сохранить эти данные.
Форму можно попробовать локально. Настоящее сохранение начнётся после настройки Supabase и входа.
Заголовок заявки
Система
Приоритет
Описание
Добавить заявку
Название проекта
Организация / донор
Состояние
Прогресс
Заметки
Добавить проект
Файл
Выбрать файл
Заметка
Загрузить файл
Бюджет
Благополучатели
необязательно
Состояние
Приоритет
Все состояния
Все приоритеты
Сортировка
Сначала новые
Умный приоритет
Linux
Windows
Odoo
Сети
Другое
Открыта
В работе
Ожидание
Решена
Закрыта
Низкий
Средний
Высокий
Срочный
Планирование
Активный
Приостановлен
Завершён
Нет подходящих заявок.
Нет подходящих проектов.
Файлов пока нет.
Нет результатов по этому запросу.
Удалить
Скачать
Изменить состояние заявки
Изменить состояние проекта
Предпросмотр
Войти
Создать учётную запись
Закрыть
Вход недоступен, пока данные Supabase не добавлены в config.js. Затем можно создать учётную запись или войти по почте и паролю.
Хорошо
Введите почту и пароль, чтобы открыть рабочее пространство.
Создайте учётную запись по почте и паролю. Проект может попросить подтвердить почту перед входом.
Учётная запись создана. Если подтверждение почты включено, откройте письмо и затем войдите.
Электронная почта
Пароль
Войти
Создать учётную запись
Создать учётную запись
У меня есть учётная запись
Войти
Выйти
HTS — портал технической поддержки и сопровождения гуманитарных проектов и международных организаций.
Контакт
Умный поиск
Искать в заявках, проектах и файлах…
Заявки
Проекты
Файлы
Нормализованный арабский поиск с допуском опечаток на арабской и латинской графике по всем записям.
Фон
Космическая сеть
Изумрудное сияние
Королевская туманность
Спокойный режим
Другие языки
Язык
Операционные показатели
Приоритет, здоровье проектов, хранилище и готовность — считаются в браузере.
Оценки учитывают тяжесть, состояние, возраст относительно окна обслуживания и критичность системы. Здоровье проекта сравнивает прогресс с графиком, находит застой и соотносит бюджет с числом благополучателей. Внешняя модель не вызывается.
Индекс операционной готовности
Заявки по состоянию
Заявки по приоритету
Среднее выполнение проектов
Сводка хранилища
Полоса использует ориентир 2 ГБ для индекса. Предел загрузки остаётся 50 МБ на файл.
Файлы
Занято
Нет данных
Готово
Стабильно
Наблюдать
Критично
Открытая нагрузка
Срок превышен
Показатели строятся по вашим заявкам, проектам и файлам. Войдите, чтобы загрузить живые записи.
Умный приоритет
Критично
Высокий
Средний
Низкий
Срок превышен
Тяжесть {severity} · состояние {status} · система {system} · время {time}
Здоровье
Риск
Ожидается {value}%
Высокий риск
Средний риск
Низкий риск
Проект идёт по плану. Сохраняйте текущий темп.
Прогресс опережает ожидаемый график. Держите темп и фиксируйте, что работает.
Прогресс отстаёт от ожидаемого графика. Проверьте состав, препятствия и план сдачи.
Проект застопорился: мало недавнего движения. Назовите препятствие и дату возобновления.
Проект приостановлен. Запишите причину и условие возобновления.
Отмечен завершённым при прогрессе ниже 90%. Подтвердите закрытие перед архивацией.
Бюджет мал для числа благополучателей. Проверьте, покрывают ли ресурсы обязательство.
Стоимость на благополучателя высока. Проверьте эффективность расходов.
Добавьте бюджет и число благополучателей, чтобы баланс ресурсов вошёл в индекс здоровья.
Удалить эту заявку?
Удалить этот проект?
Удалить этот файл?
Заявка добавлена только в локальный предпросмотр.
Заявка сохранена.
Состояние изменено только в локальном предпросмотре.
Состояние заявки обновлено.
Заявка убрана из локального предпросмотра.
Заявка удалена.
Проект добавлен только в локальный предпросмотр.
Проект сохранён.
Проект убран из локального предпросмотра.
Проект удалён.
Состояние проекта обновлено.
Файл больше 50 МБ.
Файл добавлен в локальный предпросмотр и не загружен.
Файл загружен.
Файл убран из локального предпросмотра.
Файл удалён.
Скачивание доступно после настройки Supabase и входа.
Файл недоступен.
Вход выполнен.
Учётная запись создана, вход выполнен.
Выход выполнен.
Не удалось загрузить библиотеку Supabase. Проверьте соединение и обновите страницу.
Почта или пароль неверны.
Сначала подтвердите адрес электронной почты.
Эта почта уже зарегистрирована. Попробуйте войти.
Пароль слишком короткий. Используйте не менее 6 символов.
Нет доступа. Убедитесь, что выполнен supabase/schema.sql и вы вошли в систему.
Не удалось открыть хранилище hts-files.
Не удалось связаться с Supabase. Проверьте адрес в config.js.
Операция не выполнена. Проверьте настройку и повторите попытку.
Введите заголовок заявки.
Введите описание заявки.
Введите название проекта.
Введите организацию или донора.
Выберите файл для загрузки.
Введите действительный адрес электронной почты.
Введите пароль не короче 6 символов.
Б
КБ
МБ
ГБ
`),
    pt: pack(keys, `
HTS | Suporte técnico e projetos humanitários
Portal da empresa HTS para suporte técnico, sistemas operativos e acompanhamento de projetos humanitários de organizações internacionais.
Saltar para o conteúdo
Empresa HTS
Suporte técnico e projetos humanitários
Suporte técnico claro e um acompanhamento mais preciso dos projetos humanitários
Reunimos a operação de Linux, Windows, Odoo e redes com a gestão de projetos humanitários de organizações internacionais num único espaço.
01
Sistemas operativos
Linux e Windows: instalação, atualizações, falhas e permissões de utilizadores.
02
Odoo e redes
Operação da plataforma Odoo, ligação dos escritórios e estabilidade da ligação interna.
03
Projetos humanitários
Acompanhamento de doadores e organizações internacionais, do estado de execução e do progresso.
A configuração do Supabase é necessária antes de gravar de verdade
O site está em modo de pré-visualização. Coloque o endereço do projeto e a chave publicável em
, e depois execute
no editor SQL. Não use a chave secreta.
Uma chave secreta não é aceite no site
Substitua o valor em config.js pela chave publicável. Não coloque service_role nem uma chave sb_secret numa página pública.
Não foi possível contactar a biblioteca Supabase
Não foi possível carregar @supabase/supabase-js. Recarregue a página quando a ligação estiver disponível.
Área de trabalho
Os registos abaixo pertencem à sua conta Supabase.
Entre para ver os seus registos e criar pedidos, projetos e ficheiros.
Os dados mostrados são apenas uma pré-visualização do aspeto. Nada é gravado até a configuração estar concluída.
Pedidos
Projetos
Ficheiros
Secções da área de trabalho
Suporte técnico e sistemas operativos
Projetos humanitários e organizações
Armazenamento de dados e ficheiros
Pedidos de suporte
Crie um pedido e depois filtre-o por estado e prioridade, ou ordene pela prioridade inteligente.
Projetos e organizações
Nome do projeto, organização ou doador, estado, progresso e notas.
Ficheiros
Os ficheiros são enviados para o depósito privado hts-files, com um limite de 50 MB por ficheiro.
Entre para gravar estes dados.
Pode experimentar o formulário localmente. A gravação real começa depois de configurar o Supabase e entrar.
Título do pedido
Sistema
Prioridade
Descrição
Adicionar pedido
Nome do projeto
Organização / doador
Estado
Progresso
Notas
Adicionar projeto
Ficheiro
Escolher um ficheiro
Nota
Enviar ficheiro
Orçamento
Beneficiários
opcional
Estado
Prioridade
Todos os estados
Todas as prioridades
Ordenação
Mais recentes
Prioridade inteligente
Linux
Windows
Odoo
Redes
Outro
Aberto
Em curso
Em espera
Resolvido
Fechado
Baixa
Média
Alta
Urgente
Planeamento
Ativo
Em pausa
Concluído
Não há pedidos correspondentes.
Não há projetos correspondentes.
Ainda não há ficheiros.
Nenhum resultado corresponde a esta pesquisa.
Eliminar
Transferir
Alterar o estado do pedido
Alterar o estado do projeto
Pré-visualização
Entrar
Criar conta
Fechar
A entrada não está disponível até os dados do Supabase serem adicionados em config.js. Depois pode criar uma conta ou entrar com o e-mail e a palavra-passe.
Está bem
Introduza o e-mail e a palavra-passe para abrir a área de trabalho.
Crie uma conta com e-mail e palavra-passe. O projeto pode pedir a confirmação do e-mail antes da entrada.
Conta criada. Se a confirmação por e-mail estiver ativa, abra a mensagem e depois entre.
E-mail
Palavra-passe
Entrar
Criar a conta
Criar conta
Já tenho uma conta
Entrar
Sair
HTS — portal de suporte técnico e acompanhamento de projetos humanitários e organizações internacionais.
Contacto
Pesquisa inteligente
Pesquisar pedidos, projetos e ficheiros…
Pedidos
Projetos
Ficheiros
Pesquisa árabe normalizada e tolerante a erros, em árabe e em alfabeto latino, em todos os registos.
Fundo
Rede cósmica
Aurora esmeralda
Nebulosa real
Modo limpo
Mais idiomas
Idioma
Indicadores operacionais
Prioridade, saúde dos projetos, armazenamento e prontidão — calculados no navegador.
As pontuações usam a gravidade, o estado, a idade face à janela de serviço e a criticidade do sistema. A saúde do projeto compara o progresso com o calendário, deteta bloqueios e equilibra orçamento e beneficiários. Nenhum modelo externo é chamado.
Índice de prontidão operacional
Pedidos por estado
Pedidos por prioridade
Conclusão média dos projetos
Resumo do armazenamento
A barra usa um teto de referência de 2 GB para o índice. O limite de envio continua a ser 50 MB por ficheiro.
Ficheiros
Usado
Sem dados
Pronto
Estável
Vigiar
Crítico
Carga em aberto
Prazo ultrapassado
Os indicadores usam os seus pedidos, projetos e ficheiros. Entre para carregar os registos reais.
Prioridade inteligente
Crítico
Alto
Médio
Baixo
Prazo ultrapassado
Gravidade {severity} · estado {status} · sistema {system} · tempo {time}
Saúde
Risco
Esperado {value}%
Risco alto
Risco médio
Risco baixo
O projeto está no rumo. Mantenha o ritmo atual.
O progresso está à frente do calendário esperado. Mantenha o ritmo e documente o que funciona.
O progresso está atrás do calendário esperado. Reveja a equipa, os bloqueios e o plano de entrega.
Projeto parado: há pouco movimento recente. Nomeie o bloqueio e uma data de retoma.
Projeto em pausa. Registe o motivo e a condição para retomar.
Marcado como concluído com progresso abaixo de 90%. Confirme o fecho antes de arquivar.
O orçamento é curto para o número de beneficiários. Verifique se os recursos cobrem o compromisso.
O custo por beneficiário é alto. Reveja a eficiência da despesa.
Acrescente o orçamento e o número de beneficiários para incluir o equilíbrio de recursos no índice de saúde.
Eliminar este pedido?
Eliminar este projeto?
Eliminar este ficheiro?
O pedido foi adicionado apenas à pré-visualização local.
Pedido guardado.
O estado mudou apenas na pré-visualização local.
Estado do pedido atualizado.
O pedido foi retirado da pré-visualização local.
Pedido eliminado.
O projeto foi adicionado apenas à pré-visualização local.
Projeto guardado.
O projeto foi retirado da pré-visualização local.
Projeto eliminado.
Estado do projeto atualizado.
O ficheiro excede 50 MB.
O ficheiro foi adicionado à pré-visualização local e não foi enviado.
Ficheiro enviado.
O ficheiro foi retirado da pré-visualização local.
Ficheiro eliminado.
A transferência fica disponível depois de configurar o Supabase e entrar.
O ficheiro não está disponível.
Sessão iniciada.
Conta criada e sessão iniciada.
Sessão terminada.
Não foi possível carregar a biblioteca Supabase. Verifique a ligação e recarregue a página.
O e-mail ou a palavra-passe está incorreto.
Confirme primeiro o endereço de e-mail.
Este e-mail já está registado. Tente entrar.
A palavra-passe é demasiado curta. Use pelo menos 6 caracteres.
Permissão recusada. Confirme que supabase/schema.sql foi executado e que entrou.
Não foi possível aceder ao depósito hts-files.
Não foi possível contactar o Supabase. Verifique o endereço em config.js.
A operação falhou. Verifique a configuração e tente de novo.
Introduza o título do pedido.
Introduza a descrição do pedido.
Introduza o nome do projeto.
Introduza a organização ou o doador.
Escolha um ficheiro para enviar.
Introduza um e-mail válido.
Introduza uma palavra-passe com pelo menos 6 caracteres.
B
KB
MB
GB
`),
  };
}
