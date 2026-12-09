/**
 * Joud · donor notes + automatic thank-you email
 * ------------------------------------------------
 * Setup (once, about 5 minutes):
 * 1. Open https://script.new while signed in to the Google account that should send the emails.
 * 2. Delete everything in the editor, paste this whole file, and click Save.
 * 3. Click Deploy > New deployment > type "Web app".
 *      Execute as: Me    Who has access: Anyone
 *    Click Deploy, allow the permissions, and copy the Web app URL.
 * 4. Send that URL to be pasted into the page (GAS_URL).
 * Every note is saved to a Google Sheet called "Joud donor notes" in that account's Drive,
 * and the team gets a copy at TEAM_EMAIL. Free Gmail accounts can send about 100 emails a day.
 */

const TEAM_EMAIL = 'joudgaza@proton.me';
const SITE = 'https://dushito22.github.io/joud/';
const IMG = 'https://dushito22.github.io/joud/email/';
const SHEET_NAME = 'Joud donor notes';

function doPost(e) {
  const p = (e && e.parameter) || {};
  const d = {
    name: clean(p.name, 60),
    email: clean(p.email, 120).toLowerCase(),
    message: clean(p.message, 600),
    intent: clean(p.intent, 40),
    amount: clean(p.amount, 20),
    coin: clean(p.coin, 12),
    network: clean(p.network, 40),
    lang: p.lang === 'ar' ? 'ar' : 'en',
  };
  if (clean(p.website, 10)) return json({ ok: true }); // honeypot: bots fill hidden fields
  sheet().appendRow([new Date(), d.name, d.email, d.message, d.intent, d.amount, d.coin, d.network, d.lang]);

  const validEmail = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(d.email);
  if (validEmail) {
    MailApp.sendEmail({
      to: d.email,
      subject: d.lang === 'ar' ? 'جزاك الله خيرًا · جود' : 'JazakAllahu khayran · Joud',
      htmlBody: buildEmail(d),
      name: 'Joud · جود',
      replyTo: TEAM_EMAIL,
    });
  }
  MailApp.sendEmail({
    to: TEAM_EMAIL,
    subject: `New note: ${d.name || 'Anonymous'} · ${d.amount ? '$' + d.amount : ''} ${d.intent}`.trim(),
    body: [
      `Name: ${d.name || '-'}`, `Email: ${d.email || '-'}`, `Intention: ${d.intent || '-'}`,
      `Amount: ${d.amount ? '$' + d.amount : '-'}`, `Sent in: ${d.coin} on ${d.network}`, '', `Message:`, d.message || '-',
      '', validEmail ? 'A thank-you email was sent automatically.' : 'No email given, so no thank-you was sent.',
    ].join('\n'),
    replyTo: validEmail ? d.email : TEAM_EMAIL,
  });
  return json({ ok: true });
}

function doGet() { return json({ ok: true, service: 'joud-notes' }); }

function sheet() {
  const files = DriveApp.getFilesByName(SHEET_NAME);
  let ss = files.hasNext() ? SpreadsheetApp.open(files.next()) : null;
  if (!ss) {
    ss = SpreadsheetApp.create(SHEET_NAME);
    ss.getSheets()[0].appendRow(['Time', 'Name', 'Email', 'Message', 'Intention', 'Amount (USD)', 'Coin', 'Network', 'Language']);
    ss.getSheets()[0].setFrozenRows(1);
  }
  return ss.getSheets()[0];
}
function clean(v, n) { return String(v || '').replace(/[<>]/g, '').trim().slice(0, n); }
function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }
function json(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }

const INTENT_AR = { 'Sadaqah': 'صدقة', 'Zakat': 'زكاة', 'Sadaqah Jariyah': 'صدقة جارية', 'Zakat al-Fitr': 'زكاة الفطر', 'Fidya / Kaffarah': 'فدية / كفّارة', 'support for the helpers': 'دعم المساعدين' };

function buildEmail(d) {
  const ar = d.lang === 'ar';
  const dir = ar ? 'rtl' : 'ltr';
  const font = ar ? "Tahoma,Arial,sans-serif" : "Arial,Helvetica,sans-serif";
  const first = d.name ? esc(d.name.split(' ')[0]) : '';
  const T = ar ? {
    hello: first ? `أخي الكريم / أختي الكريمة ${first}،` : 'أخي الكريم / أختي الكريمة،',
    h1: 'وصلتنا رسالتك، وعطاؤك في الطريق إلى أهله.',
    p1: 'سنتحقّق من التحويل من جهتنا، ثم نشتري بها من الأسواق المحلية ونحملها بأيدينا إلى أسرةٍ تنتظر. وحين يصل، نكتب لك بما صار إليه عطاؤك، ومعه صورة إن أمكن، إن شاء الله.',
    gift: 'عطاؤك', intent: 'النيّة', amount: 'المبلغ', via: 'أُرسل عبر', yours: 'كلماتك',
    trans: 'وما تنفقوا من خيرٍ فلأنفسكم · البقرة ٢٧٢',
    dua: 'نسأل الله أن يتقبّل منك، وأن يبارك لك في مالك وأهلك، وأن يجعله نورًا لك يوم تلقاه.',
    sign: 'إخوتكم وأخواتكم في غزة', share: 'شارك الصفحة مع من تحب', reply: 'للتواصل، ردّ على هذه الرسالة مباشرة.',
    on: 'على',
  } : {
    hello: first ? `Dear ${first},` : 'Dear friend,',
    h1: 'Your note reached us, and your gift is on its way to a family.',
    p1: 'We will check the transfer on our side, then buy what is needed in the local markets and carry it by hand to a family that is waiting. When it arrives, we will write to tell you what your gift became, with a photo when we can, insha\'Allah.',
    gift: 'Your gift', intent: 'Intention', amount: 'Amount', via: 'Sent in', yours: 'Your words',
    trans: '“Whatever good you give is for your own souls.” · Al-Baqarah 2:272',
    dua: 'May Allah accept it from you, put barakah in your wealth and your family, and make it a light for you on the Day you meet Him.',
    sign: 'Your brothers and sisters in Gaza', share: 'Share the page with someone you love', reply: 'To reach us, just reply to this email.',
    on: 'on',
  };
  const intentTxt = ar ? (INTENT_AR[d.intent] || esc(d.intent)) : esc(d.intent);
  const rows = [
    d.intent ? [T.intent, intentTxt] : null,
    d.amount ? [T.amount, '$' + esc(d.amount)] : null,
    d.coin ? [T.via, `${esc(d.coin)} ${T.on} ${esc(d.network)}`] : null,
  ].filter(Boolean);
  const giftRows = rows.map(([k, v]) => `<tr><td style="padding:7px 0;font-size:13px;color:#8FA398;">${k}</td><td align="${ar ? 'left' : 'right'}" style="padding:7px 0;font-size:14px;font-weight:700;color:#F2EDE1;">${v}</td></tr>`).join('');

  return `<!DOCTYPE html><html lang="${d.lang}" dir="${dir}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark light"><title>JazakAllahu khayran</title></head>
<body style="margin:0;padding:0;background:#041A13;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:#041A13;"><tr><td align="center" style="padding:26px 12px;">
<table role="presentation" width="560" cellpadding="0" cellspacing="0" border="0" dir="${dir}" style="width:560px;max-width:560px;background:#06251C;border:1px solid #2D3E2A;border-radius:20px;overflow:hidden;">
  <tr><td style="height:5px;line-height:5px;font-size:0;background:#C8A456;">&nbsp;</td></tr>
  <tr><td align="center" style="padding:30px 30px 0;">
    <img src="${IMG}ty-joud.png" width="76" alt="جود" style="display:block;width:76px;height:auto;border:0;">
  </td></tr>
  <tr><td align="center" style="padding:22px 30px 0;">
    <img src="${IMG}ty-star.png" width="46" alt="" style="display:block;width:46px;height:auto;border:0;">
  </td></tr>
  <tr><td align="center" style="padding:6px 20px 0;">
    <img src="${IMG}ty-jazak.png" width="460" alt="جزاك الله خيرا" style="display:block;width:100%;max-width:460px;height:auto;border:0;">
  </td></tr>
  <tr><td align="center" style="padding:0 20px;">
    <img src="${IMG}ty-taqabbal.png" width="250" alt="تقبل الله منك" style="display:block;width:250px;max-width:70%;height:auto;border:0;">
  </td></tr>
  <tr><td style="padding:24px 34px 0;font-family:${font};text-align:${ar ? 'right' : 'left'};">
    <p style="margin:0;font-size:15px;color:#F2EDE1;">${T.hello}</p>
    <h1 style="margin:12px 0 0;font-size:22px;line-height:1.4;font-weight:700;color:#F2EDE1;">${T.h1}</h1>
    <p style="margin:12px 0 0;font-size:15px;line-height:1.75;color:#C9C4B6;">${T.p1}</p>
  </td></tr>
  ${rows.length ? `<tr><td style="padding:20px 34px 0;font-family:${font};">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#0A3326;border:1px solid #1F4A39;border-radius:14px;"><tr><td style="padding:14px 18px;">
      <p style="margin:0 0 4px;font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:#C8A456;">${T.gift}</p>
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0">${giftRows}</table>
    </td></tr></table>
  </td></tr>` : ''}
  ${d.message ? `<tr><td style="padding:16px 34px 0;font-family:${font};">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td style="border-${ar ? 'right' : 'left'}:3px solid #C8A456;padding:4px 16px;">
      <p style="margin:0 0 4px;font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:#C8A456;">${T.yours}</p>
      <p style="margin:0;font-family:Georgia,'Times New Roman',serif;font-style:italic;font-size:16px;line-height:1.6;color:#F2EDE1;">${esc(d.message).replace(/\n/g, '<br>')}</p>
    </td></tr></table>
  </td></tr>` : ''}
  <tr><td align="center" style="padding:28px 24px 0;">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-top:1px solid #2D3E2A;"><tr><td align="center" style="padding-top:22px;">
      <img src="${IMG}ty-verse.png" width="440" alt="وما تنفقوا من خير فلأنفسكم" style="display:block;width:100%;max-width:440px;height:auto;border:0;">
      <p style="margin:4px 0 0;font-family:Georgia,'Times New Roman',serif;font-style:italic;font-size:14px;color:#C9C4B6;">${T.trans}</p>
    </td></tr></table>
  </td></tr>
  <tr><td align="center" style="padding:20px 40px 0;font-family:${font};">
    <p style="margin:0;font-size:15px;line-height:1.75;color:#E6CD8F;">${T.dua}</p>
  </td></tr>
  <tr><td align="center" style="padding:24px 34px 0;font-family:${font};">
    <table role="presentation" cellpadding="0" cellspacing="0"><tr><td bgcolor="#2DB46A" style="border-radius:999px;">
      <a href="${SITE}?ref=thanks" target="_blank" style="display:inline-block;padding:13px 28px;font-family:${font};font-size:14px;font-weight:700;color:#03170D;text-decoration:none;border-radius:999px;">${T.share}</a>
    </td></tr></table>
  </td></tr>
  <tr><td align="center" style="padding:26px 34px 30px;font-family:${font};">
    <p style="margin:0;font-size:14px;color:#F2EDE1;">${T.sign}</p>
    <p style="margin:6px 0 0;font-size:12px;color:#8FA398;">${T.reply} · <a href="mailto:${TEAM_EMAIL}" style="color:#E6CD8F;">${TEAM_EMAIL}</a></p>
  </td></tr>
  <tr><td style="height:5px;line-height:5px;font-size:0;background:#C8A456;">&nbsp;</td></tr>
</table>
</td></tr></table>
</body></html>`;
}
