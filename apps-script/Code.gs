/**
 * ÁUREA Centro Histórico: captura de contactos del dossier.
 *
 * Cada solicitud del formulario del dossier:
 *   1. Guarda WhatsApp, correo, fecha y origen en una hoja de Google Sheets.
 *   2. Envía por correo el dossier (archivo en Google Drive) a la persona.
 *   3. (Opcional) avisa por correo a una dirección interna.
 *
 * Configuración: en el editor de Apps Script, Configuración del proyecto >
 * Propiedades de la secuencia de comandos, agrega:
 *   SHEET_ID         ID de la hoja de cálculo donde se guardan los contactos
 *   DOSSIER_FILE_ID  ID del PDF del dossier en Google Drive
 *   NOTIFY_EMAIL     (opcional) correo interno que recibe un aviso por cada solicitud
 *
 * Publicación: Implementar > Nueva implementación > Aplicación web
 *   Ejecutar como: Yo    ·    Quién tiene acceso: Cualquier persona
 * Copia la URL de la aplicación web en DOSSIER_ENDPOINT (js/main.js).
 */

const SHEET_NAME = 'Contactos';

function doPost(e) {
  try {
    const data = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    const tel = String(data.whatsapp || '').replace(/\D/g, '');
    const mail = String(data.email || '').trim();
    if (tel.length < 10 || !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(mail)) {
      return json_({ ok: false, error: 'datos_invalidos' });
    }

    const props = PropertiesService.getScriptProperties();
    saveContact_(props.getProperty('SHEET_ID'), tel, mail, String(data.origen || 'dossier'));
    sendDossier_(props.getProperty('DOSSIER_FILE_ID'), mail);

    const notify = props.getProperty('NOTIFY_EMAIL');
    if (notify) {
      MailApp.sendEmail(notify, 'Nuevo contacto para dossier ÁUREA',
        'WhatsApp: ' + tel + '\nCorreo: ' + mail + '\nFecha: ' + new Date());
    }
    return json_({ ok: true });
  } catch (err) {
    return json_({ ok: false, error: String(err) });
  }
}

/** Guarda la fila en la hoja "Contactos" (la crea con encabezados si no existe). */
function saveContact_(sheetId, tel, mail, origen) {
  const ss = SpreadsheetApp.openById(sheetId);
  const sh = ss.getSheetByName(SHEET_NAME) || ss.insertSheet(SHEET_NAME);
  if (sh.getLastRow() === 0) sh.appendRow(['Fecha', 'WhatsApp', 'Correo', 'Origen']);
  sh.appendRow([new Date(), tel, mail, origen]);
}

/**
 * Envía el dossier como adjunto. Gmail admite adjuntos de hasta 25 MB;
 * si el PDF pesa más, cambia el body para incluir file.getUrl() en lugar del adjunto.
 */
function sendDossier_(fileId, mail) {
  const file = DriveApp.getFileById(fileId);
  MailApp.sendEmail({
    to: mail,
    subject: 'Dossier ÁUREA Centro Histórico',
    body: 'Gracias por tu interés en ÁUREA Centro Histórico. Te compartimos el dossier en este correo.',
    attachments: [file.getBlob()]
  });
}

function json_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}
