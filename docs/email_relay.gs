/**
 * HYDRA email relay (Google Apps Script).
 * Sends HYDRA's approved TEST alerts from your own Gmail, because the website's host blocks normal email (SMTP).
 * Setup: script.google.com -> New project -> paste this -> change SECRET -> Deploy -> New deployment ->
 *        type "Web app", Execute as "Me", Who has access "Anyone" -> Deploy -> copy the web-app URL.
 * Then put EMAIL_RELAY_URL (that URL) and EMAIL_RELAY_SECRET (the same SECRET) in Streamlit Secrets.
 */
const SECRET = 'change-me-to-a-long-random-password';
const MAX_RECIPIENTS = 10;

function doPost(e) {
  try {
    const data = JSON.parse(e.postData.contents);
    if (data.secret !== SECRET) return ContentService.createTextOutput('DENIED');
    const to = (data.to || []).slice(0, MAX_RECIPIENTS);
    if (!to.length) return ContentService.createTextOutput('NO RECIPIENTS');
    MailApp.sendEmail({
      to: Session.getActiveUser().getEmail(),  // to yourself; the team is in Bcc so nobody sees the others
      bcc: to.join(','),
      subject: String(data.subject || 'HYDRA test alert').slice(0, 200),
      body: String(data.text || ''),
      htmlBody: String(data.html || ''),
      name: 'HYDRA test alerts',
    });
    return ContentService.createTextOutput('OK');
  } catch (err) {
    return ContentService.createTextOutput('ERROR ' + err.message);
  }
}
