/**
 * KEIBA NINE - private JRDB mail summarizer (standalone Google Apps Script).
 *
 * Runs INSIDE the owner's Google account. No paid email text, provider metrics,
 * odds, credentials, raw indices, mark glyphs or raw mail is sent to Render.
 * Only the owner's approved candidate-only relative percentile projection
 * may accompany a validated same-edition final reference.
 * The authenticated owner-only reference can also read derived horse-number
 * candidate groups from the explicitly identified preday mark column.
 * No underlying mail, paid scores or actual bets are persisted.
 *
 * Requires a one-time Gmail authorization + Web app deployment by the owner.
 * Never publish KEIBA_BRIDGE_TOKEN, the deployment URL/token pair, or mail.
 */
'use strict';
const KEIBA_TZ = 'Asia/Tokyo';
const KEIBA_SCHEMA = 'keiba-nine-mail-bridge-v1';
const KEIBA_PREDAY_CALENDAR_SCHEMA = 'arc-owner-preday-mail-calendar-v1';
const KEIBA_PREDAY_REFERENCE_SCHEMA = 'arc-owner-preday-mark-reference-v1';
const KEIBA_SOKAKU_SCHEMA = 'arc-owner-sokaku-calendar-v1';
const ARC_ARCHIVE_SCHEMA = 'arc-race-google-archive-v1';
const ARC_REFERENCE_KINDS = ['referencePreday', 'referenceFinal'];
const ARC_ARCHIVE_KINDS = ['prestart', 'research79', ...ARC_REFERENCE_KINDS];
const ARC_SHEETS_SCOPE = 'https://www.googleapis.com/auth/spreadsheets';
const ARC_ARCHIVE_HEADERS = ['race_day', 'track', 'race_no', 'stored_at',
                             'scheduled_off_at', 'receipt_sha256', 'receipt_json'];
// All 10 JRA tracks. Race/date/time still must match the private forecast.
const KEIBA_VENUES = ['札幌', '函館', '福島', '新潟', '東京',
                      '中山', '中京', '京都', '阪神', '小倉'];
const KEIBA_ALLOWED = [
  'jrdb-minig2@mailman.jrdb.com',
  'jrdb-hotg3@mailman.jrdb.com'
];
function keibaDate_(date) {
  return Utilities.formatDate(date, KEIBA_TZ, 'yyyy-MM-dd');
}
function keibaClock_(date) {
  return Utilities.formatDate(date, KEIBA_TZ, 'HH:mm');
}
function keibaMinutes_(hhmm) {
  const nums = String(hhmm).split(':').map(Number);
  return nums[0] * 60 + nums[1];
}
function keibaMatchEmail_(message) {
  const subject = String(message.getSubject() || '');
  const match = subject.match(/^\[Jrdb-(minig2|hotg3)\s+\d+\]\s+(?:\d+回)?(札幌|函館|福島|新潟|東京|中山|中京|京都|阪神|小倉)\d+日([1-9]|1[0-2])R$/i);
  if (!match) return null;
  const expectedSender = 'jrdb-' + match[1].toLowerCase() + '@mailman.jrdb.com';
  const actualSender = String(message.getFrom() || '').toLowerCase();
  if (!actualSender.includes(expectedSender)) return null;
  const receivedAt = message.getDate();
  const data = String(message.getPlainBody() || '');
  const clock = data.match(/([01]?\d|2[0-3]):([0-5]\d)\s*発走/);
  if (!clock) return null;
  const time = clock[1].padStart(2, '0') + ':' + clock[2];
  const observedAt = keibaClock_(receivedAt);
  if (keibaMinutes_(observedAt) > keibaMinutes_(time) - 2) return null;
  const entry = {
    track: match[2], race: Number(match[3]),
    time: time, observedAt: observedAt,
    type: match[1].toLowerCase(), date: keibaDate_(receivedAt),
    going: '未確認', paddock: []
  };
  if (entry.type === 'hotg3') {
    const going = data.match(/馬場[：:]\s*(良|稍重|重|不良)/);
    if (going) entry.going = going[1];
  } else {
    // The mini mail has an explicit "総合 パドック点" header.
    // Read only the top three paddock horse *numbers*, never the scores.
    const section = data.split(/総合\s+パドック点/)[1];
    if (section) {
      const top = section.split(/パドック☆|激走[：:]/)[0];
      for (const line of top.split(/\r?\n/)) {
        const m = line.match(/^\s*[◎○▲注△☆]\s*\d{1,2}\s+[◎○▲注△☆]\s*(\d{1,2})(?:\s|\()/);
        if (m) {
          const number = Number(m[1]);
          if (number >= 1 && number <= 18 && !entry.paddock.includes(number))
            entry.paddock.push(number);
        }
        if (entry.paddock.length === 3) break;
      }
    }
  }
  return entry;
}
/**
 * Install once from the Apps Script editor. The trigger is idempotent.
 * A minute is a polling interval, NOT guaranteed exact delivery timing.
 */
function installKeibaMailTrigger() {
  const properties = PropertiesService.getScriptProperties();
  if (!properties.getProperty('KEIBA_BRIDGE_TOKEN'))
    throw new Error('First run createKeibaBridgeToken and save the value privately.');
  const found = ScriptApp.getProjectTriggers().some(trigger =>
    trigger.getHandlerFunction() === 'syncKeibaMail');
  if (!found)
    ScriptApp.newTrigger('syncKeibaMail').timeBased().everyMinutes(1).create();
}
function createKeibaBridgeToken() {
  const properties = PropertiesService.getScriptProperties();
  if (!properties.getProperty('KEIBA_BRIDGE_TOKEN')) {
    const token = (Utilities.getUuid() + Utilities.getUuid()).replace(/-/g, '');
    properties.setProperty('KEIBA_BRIDGE_TOKEN', token);
  }
  // Read and copy KEIBA_BRIDGE_TOKEN from Project Settings -> Script properties.
  // Deliberately do not print a secret in execution logs.
}
/** Polls the owner's own inbox. Never changes any forecast or purchase. */
function syncKeibaMail() {
  const now = new Date();
  const today = keibaDate_(now);
  const hhmm = keibaClock_(now);
  if (keibaMinutes_(hhmm) < 9 * 60 || keibaMinutes_(hhmm) >= 17 * 60)
    return;
  const properties = PropertiesService.getScriptProperties();
  const captureReference = properties.getProperty('ARC_REFERENCE_ARCHIVE_ENABLED') === '1';
  const stageMessages = {mini: [], hot: []};
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(1000)) return;
  try {
    const key = 'KEIBA_MAIL_DAY_' + today.replace(/-/g, '');
    const existing = JSON.parse(properties.getProperty(key) || '{}');
    const records = existing.records || {};
    const processed = new Set(existing.processed || []);
    for (const sender of KEIBA_ALLOWED) {
      const query = 'from:' + sender + ' newer_than:3h';
      const threads = GmailApp.search(query, 0, 60);
      for (const thread of threads) {
        for (const message of thread.getMessages()) {
          if (captureReference && message.getDate() <= now &&
              now - message.getDate() <= 1800000) {
            const bucket = sender.includes('minig2') ? stageMessages.mini : stageMessages.hot;
            if (bucket.length < 80) bucket.push(message);
          }
          const messageId = message.getId();
          if (processed.has(messageId)) continue;
          processed.add(messageId);
          const parsed = keibaMatchEmail_(message);
          if (!parsed || parsed.date !== today) continue;
          // Even if the email was received pre-start, a delayed trigger must
          // NEVER newly publish a record at or after the race's cutoff.
          if (keibaMinutes_(hhmm) >= keibaMinutes_(parsed.time) - 2)
            continue;
          const id = parsed.track + ':' + parsed.race;
          const entry = records[id] || {
            track: parsed.track, race: parsed.race, time: parsed.time,
            observedAt: parsed.observedAt, ground: '未確認', paddock: []
          };
          if (entry.time !== parsed.time) continue;
          if (entry.observedAt < parsed.observedAt)
            entry.observedAt = parsed.observedAt;
          if (parsed.going !== '未確認') entry.ground = parsed.going;
          if (parsed.paddock.length) entry.paddock = parsed.paddock;
          records[id] = entry;
        }
      }
    }
    const values = Object.keys(records).map(k => records[k]);
    // Hold the going-only part privately until a mini paddock mail arrives.
    // Incomplete records are NEVER returned from doPost.
    // Keep only minimal records, not the mailbox contents. Max ScriptProperty 9KB.
    const saved = {records: {}, processed: Array.from(processed).slice(-180)};
    for (const v of values) saved.records[v.track + ':' + v.race] = v;
    properties.setProperty(key, JSON.stringify(saved));
    properties.setProperty('KEIBA_MAIL_LAST_CHECK', today + ' ' + hhmm);
    // Remove the previous day's ephemeral notes; never keep source texts.
    const old = new Date(now.getTime() - 86400000);
    properties.deleteProperty('KEIBA_MAIL_DAY_' + keibaDate_(old).replace(/-/g, ''));
  } finally {
    lock.releaseLock();
  }
  // The existing trigger also captures references when explicitly enabled.
  // Keep the archive lock separate from the legacy mailbox polling lock.
  if (captureReference) keibaCaptureReferenceArchives_(today, stageMessages);
}
function keibaSecureCompare_(actual, expected) {
  if (typeof actual !== 'string' || typeof expected !== 'string') return false;
  let mismatch = actual.length ^ expected.length;
  for (let i = 0; i < Math.max(actual.length, expected.length); i++)
    mismatch |= (actual.charCodeAt(i) || 0) ^ (expected.charCodeAt(i) || 0);
  return mismatch === 0;
}
/** Run from the Apps Script editor to grant Sheets access without writing. */
function authorizeArcRaceSheets() {
  ScriptApp.requireScopes(ScriptApp.AuthMode.FULL, [ARC_SHEETS_SCOPE]);
}
function arcArchiveSheet_(kind, initialize) {
  if (!ARC_ARCHIVE_KINDS.includes(kind)) throw new Error('Bad archive kind');
  const properties = PropertiesService.getScriptProperties();
  const bindingKey = 'ARC_RACE_ARCHIVE_TAB_' + kind;
  const binding = properties.getProperty(bindingKey);
  let id = properties.getProperty('ARC_RACE_ARCHIVE_SPREADSHEET_ID');
  if (binding && (!id || !binding.startsWith(id + ':')))
    throw new Error('Archive workbook identity mismatch');
  let book;
  if (id) {
    book = SpreadsheetApp.openById(id);
  } else {
    if (!initialize) return null;
    book = SpreadsheetApp.create('ARC RACE 発走前固定記録');
    id = book.getId();
    properties.setProperty('ARC_RACE_ARCHIVE_SPREADSHEET_ID', id);
  }
  const name = {prestart:'発走前固定', research79:'79点研究固定',
    referencePreday:'前情参考固定', referenceFinal:'直前参考固定'}[kind];
  let sheet = book.getSheetByName(name);
  // A renamed, deleted or replaced tab must not look like an empty archive.
  if (binding && (!sheet || binding !== id + ':' + sheet.getSheetId()))
    throw new Error('Archive tab identity mismatch');
  if (!sheet && initialize) {
    sheet = book.insertSheet(name);
    sheet.getRange(1, 1, 1, ARC_ARCHIVE_HEADERS.length)
      .setValues([ARC_ARCHIVE_HEADERS]);
    sheet.setFrozenRows(1);
  }
  if (sheet) {
    const [header] = sheet.getRange(1, 1, 1, ARC_ARCHIVE_HEADERS.length).getValues();
    if (!ARC_ARCHIVE_HEADERS.every((label, i) => header[i] === label))
      throw new Error('Archive header mismatch');
    // Adopt an existing legacy tab only on a write under the archive lock.
    if (initialize && !binding)
      properties.setProperty(bindingKey, id + ':' + sheet.getSheetId());
  }
  return sheet;
}
function arcArchiveDigest_(text) {
  return Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, text,
    Utilities.Charset.UTF_8).map(b => (b + 256) % 256)
    .map(b => b.toString(16).padStart(2, '0')).join('');
}
function arcArchiveStoredDigest_(storedAt, payloadDigest) {
  return 'v2:' + arcArchiveDigest_(JSON.stringify([storedAt, payloadDigest]));
}
function arcArchiveDateValid_(value, compact) {
  if (typeof value !== 'string') return false;
  if (compact ? !/^\d{8}$/.test(value) : !/^\d{4}-\d{2}-\d{2}$/.test(value))
    return false;
  const iso = compact
    ? value.replace(/^(\d{4})(\d{2})(\d{2})$/, '$1-$2-$3')
    : value;
  const parsed = new Date(iso + 'T00:00:00.000Z');
  return Number.isFinite(parsed.valueOf()) && parsed.toISOString().slice(0, 10) === iso;
}
function arcArchiveIdentity_(receipt, kind, date, stored = false) {
  if (!receipt || typeof receipt !== 'object' || Array.isArray(receipt) ||
      typeof receipt.signature !== 'string' || !/^[0-9a-f]{64}$/.test(receipt.signature) ||
      !receipt.snapshot || typeof receipt.snapshot !== 'object' ||
      Array.isArray(receipt.snapshot)) throw new Error('Bad receipt');
  const s = receipt.snapshot;
  const compact = date.replace(/-/g, '');
  if (ARC_REFERENCE_KINDS.includes(kind)) {
    if (s.version !== 'arc-mail-reference-receipt-v1' || s.date !== date ||
        s.sourceKind !== (kind === 'referencePreday' ? 'jrdb-preday-reference-locked' : 'jrdb-final-reference-locked') ||
        s.actualPurchase !== false || s.formalScoreReady !== false || s.officialJraVerified !== false ||
        !keibaSecureCompare_(receipt.signature, arcReferenceSign_(s)))
      throw new Error('Invalid reference receipt');
  } else if (!stored) {
    const correctKind = kind === 'prestart'
      ? s.sourceKind === 'prestart-locked'
      : s.sourceKind === 'prestart-unverified-research6-79-draft' &&
        s.version === 'owner-research6-draft-receipt-1';
    if (!correctKind || s.date !== date || s.actualPurchase !== false)
      throw new Error('Archive receipt kind or date mismatch');
  }
  // Older rows accepted capturedAt for both kinds. Keep them visible to
  // deduplication, but new prestart receipts must use Render's lockedAt.
  const issuedAt = kind === 'research79' || (stored && s.lockedAt === undefined)
    ? s.capturedAt : s.lockedAt;
  if (!KEIBA_VENUES.includes(s.track) || !Number.isInteger(s.race) ||
      s.race < 1 || s.race > 12 || ![date, compact].includes(s.date) ||
      typeof issuedAt !== 'string' || typeof s.scheduledOffAt !== 'string')
    throw new Error('Bad receipt identity');
  const captured = new Date(issuedAt).valueOf();
  const offTime = new Date(s.scheduledOffAt);
  const off = offTime.valueOf(), now = Date.now();
  if (!Number.isFinite(captured) || !Number.isFinite(off) ||
      captured >= off || captured > now) throw new Error('Not prestart');
  // Stored rows can use legacy timestamp formats. Never append a new
  // record with ambiguous offsets or a start on another Japanese date.
  const zoned = /T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})$/;
  if (!stored && (!zoned.test(issuedAt) || !zoned.test(s.scheduledOffAt)
      || keibaDate_(offTime).replace(/-/g, '') !== compact))
    throw new Error('Archive schedule date mismatch');
  return {track: s.track, race: s.race, off: s.scheduledOffAt, captured};
}
function arcArchiveRows_(sheet, date) {
  const last = sheet.getLastRow();
  if (last < 2) return [];
  const timezone = sheet.getParent().getSpreadsheetTimeZone();
  const compact = date.replace(/-/g, '');
  const iso = compact.replace(/^(\d{4})(\d{2})(\d{2})$/, '$1-$2-$3');
  return sheet.getRange(2, 1, last - 1, ARC_ARCHIVE_HEADERS.length).getValues()
    .filter(row => {
      const cell = row[0];
      const day = cell instanceof Date ? Utilities.formatDate(cell, timezone, 'yyyy-MM-dd')
        : Number.isInteger(cell) ? String(cell) : cell;
      if (day === iso || day === compact) return true;
      // A changed day cell must not hide the original receipt from deduplication.
      const content = row[6];
      if (typeof content === 'string' &&
          (content.includes(JSON.stringify(iso)) || content.includes(JSON.stringify(compact)))) {
        const snapshot = JSON.parse(content)?.snapshot;
        if (snapshot && (snapshot.date === iso || snapshot.date === compact))
          throw new Error('Archive metadata conflict');
      }
      return false;
    });
}
function arcArchiveRead_(kind, date) {
  // Serialize reads with the first write, but never initialize on a read.
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(5000)) throw new Error('Archive busy');
  try {
    const sheet = arcArchiveSheet_(kind, false);
    return sheet ? arcArchiveReceipts_(arcArchiveRows_(sheet, date), kind, date) : [];
  } finally { lock.releaseLock(); }
}
function arcArchiveReceipts_(rows, kind, date) {
  if (rows.length > 36) throw new Error('Too many archive rows');
  const checkedAt = Date.now();
  const seen = new Set();
  return rows.sort((a, b) => String(a[1]).localeCompare(String(b[1])) || a[2] - b[2])
    .map(row => {
      const key = row[1] + ':' + row[2];
      if (seen.has(key) || typeof row[6] !== 'string' || typeof row[5] !== 'string')
        throw new Error('Archive conflict');
      const payloadDigest = arcArchiveDigest_(row[6]);
      const pending = row[5].startsWith('pending:');
      const digest = pending ? row[5].slice('pending:'.length) : row[5];
      const expectedDigest = pending || digest.startsWith('v2:')
        ? arcArchiveStoredDigest_(row[3], payloadDigest) : payloadDigest;
      if (digest !== expectedDigest) throw new Error('Archive conflict');
      const receipt = JSON.parse(row[6]);
      const identity = arcArchiveIdentity_(receipt, kind, date, true);
      const storedAt = new Date(row[3]).valueOf();
      const off = new Date(identity.off).valueOf();
      if (row[1] !== identity.track || row[2] !== identity.race ||
          new Date(row[4]).valueOf() !== off || !Number.isFinite(storedAt) ||
          storedAt < identity.captured || storedAt > checkedAt || storedAt >= off)
        throw new Error('Archive metadata conflict');
      seen.add(key);
      return pending ? null : receipt;
    }).filter(receipt => receipt !== null);
}
function arcArchiveReply_(kind, date, receipts) {
  return {ok: true, schema: ARC_ARCHIVE_SCHEMA, kind, date, receipts};
}
function arcArchiveWrite_(kind, date, receipts) {
  if (!Array.isArray(receipts) || receipts.length < 1 || receipts.length > 36)
    throw new Error('Bad receipt batch');
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(5000)) throw new Error('Archive busy');
  try {
    const currentSheet = arcArchiveSheet_(kind, false);
    const existing = currentSheet ? arcArchiveRows_(currentSheet, date) : [];
    const verified = arcArchiveReceipts_(existing, kind, date);
    const storedKeys = new Set(existing.map(row => row[1] + ':' + row[2]));
    const unconfirmedKeys = new Set(existing.filter(row => row[5].startsWith('pending:'))
      .map(row => row[1] + ':' + row[2]));
    const requestKeys = new Set();
    const additions = [];
    const pendingReceipts = [];
    for (const receipt of receipts) {
      const identity = arcArchiveIdentity_(receipt, kind, date);
      const key = identity.track + ':' + identity.race;
      if (requestKeys.has(key)) throw new Error('Duplicate race in batch');
      requestKeys.add(key);
      if (storedKeys.has(key)) continue;
      const text = JSON.stringify(receipt), digest = arcArchiveDigest_(text);
      if (text.length > 49000) throw new Error('Receipt too large');
      additions.push([date, identity.track, identity.race, null, identity.off, digest, text]);
      pendingReceipts.push(receipt);
    }
    if (storedKeys.size + additions.length > 36) throw new Error('Too many archive rows');
    if (additions.length) {
      // Render caps the entire response at 250,000 UTF-8 bytes. Even if
      // a request fits, appending it must not make earlier rows unreadable.
      const reply = JSON.stringify(arcArchiveReply_(kind, date, verified.concat(pendingReceipts)));
      if (Utilities.newBlob(reply).getBytes().length > 250000)
        throw new Error('Archive day reply too large');
      // A rejected first save must not create the workbook or bind a tab.
      const checkedAt = new Date();
      if (additions.some(row => checkedAt >= new Date(row[4]))) return null;
    }
    // Preserve binding for legacy tabs when a valid retry adds no new rows.
    const sheet = arcArchiveSheet_(kind, true);
    if (additions.length) {
      const start = sheet.getLastRow() + 1;
      sheet.getRange(start, 1, additions.length, 1).setNumberFormat('@');
      sheet.getRange(start, 4, additions.length, 2).setNumberFormat('@');
      const now = new Date();
      for (const row of additions) {
        if (now >= new Date(row[4])) return null;
        row[3] = now.toISOString();
        row[5] = 'pending:' + arcArchiveStoredDigest_(row[3], row[5]);
      }
      const beforeAppend = Date.now();
      if (additions.some(row => beforeAppend >= new Date(row[4]).valueOf())) return null;
      sheet.getRange(start, 1, additions.length,
        ARC_ARCHIVE_HEADERS.length).setValues(additions);
      SpreadsheetApp.flush();
      // A row can be committed after its cutoff even when setValues began
      // before it. Publish only rows whose first flush returned in time.
      const confirmedAt = new Date();
      const metadata = additions.map(row => {
        if (confirmedAt >= new Date(row[4])) {
          unconfirmedKeys.add(row[1] + ':' + row[2]);
          return row.slice(3, 6);
        }
        const storedAt = confirmedAt.toISOString();
        return [storedAt, row[4], arcArchiveStoredDigest_(storedAt, arcArchiveDigest_(row[6]))];
      });
      sheet.getRange(start, 4, additions.length, 3).setValues(metadata);
      SpreadsheetApp.flush();
    }
    if ([...requestKeys].some(key => unconfirmedKeys.has(key))) return null;
    return additions.length
      ? arcArchiveReceipts_(arcArchiveRows_(sheet, date), kind, date) : verified;
  } finally { lock.releaseLock(); }
}

/** Read basic race coordinates from an already received 前情 email.
 * Calendar mode stays unchanged; separate owner-only reference mode extracts
 * derived candidate groups, never names, mark glyphs, indices, odds or raw mail.
 * A message is NOT independent JRA confirmation or a formal forecast. */
function keibaPredayDate_(year, month, day) {
  const value = year + '-' + month.padStart(2, '0') + '-' + day.padStart(2, '0');
  return arcArchiveDateValid_(value, false) ? value : null;
}
function keibaPredayCalendar_(message, requestedDay, now, includeReference = false, includeWaku = false) {
  const from = String(message.getFrom() || '').trim().toLowerCase();
  const address = from.match(/<([^<>]+)>$/);
  if ((address ? address[1] : from) !== 'jrdb@jrdb.com') return null;
  const venue = '(札幌|函館|福島|新潟|東京|中山|中京|京都|阪神|小倉)';
  const subjectPattern = new RegExp('^\\[jrdb-news\\.\\d+\\]\\s*【' + (includeWaku?'枠速':'前情') + '】\\s*(20\\d{2})年\\s*(\\d{1,2})月\\s*(\\d{1,2})日[（(][月火水木金土日][）)]\\s*(\\d{1,2})回' + venue + '\\s*(\\d{1,2})日目\\s*$');
  const subject = String(message.getSubject() || '').match(subjectPattern);
  if (!subject) return null;
  const day = keibaPredayDate_(subject[1], subject[2], subject[3]);
  if (day !== requestedDay) return null;
  const received = message.getDate();
  if (!received || !Number.isFinite(received.getTime()) || received.getTime() > now.getTime()) return null;
  const receivedDay = keibaDate_(received);
  const leadDays = (Date.parse(day + 'T00:00:00Z') -
                    Date.parse(receivedDay + 'T00:00:00Z')) / 86400000;
  if (![1, 2].includes(leadDays)) return null;
  const body = String(message.getPlainBody() || '');
  if (!body || body.length > 250000) return null;
  const headerPattern = new RegExp('^\\s*(20\\d{2})年\\s*(\\d{1,2})月\\s*(\\d{1,2})日[（(][月火水木金土日][）)]\\s*(\\d{1,2})回' + venue + '\\s*(\\d{1,2})日目\\s*([01]?\\d|2[0-3]):([0-5]\\d)\\s*発走\\s*$');
  // Preserve full-width blanks in the four mark columns in reference mode.
  const originalLines = body.split(/\r?\n/).filter(line => line.trim());
  if (includeWaku && originalLines[0]?.trim() !== '■枠確定速報') return null;
  const lines = originalLines.map(line => line.trim());
  const raceStarts = [];
  const races = [], seen = new Set();
  let lastTime = -1, lastRace = 0;
  for (let i = 0; i < lines.length; i++) {
    if (!/^20\d{2}年/.test(lines[i]) || !lines[i].includes('発走')) continue;
    const h = lines[i].match(headerPattern);
    // Named races have an optional title after the race number (e.g. 9Ｒ).
    // Never retain the title or use it to infer an assessment.
    const r = (lines[i + 1] || '').match(/^([1-9]|1[0-2])[ＲR](?:[ \t　]+[^\r\n]{1,80})?$/);
    const f = (lines[i + 2] || '').match(includeWaku?/(?:^|\s)([1-9]|1[0-8])頭\s*$/:/(?:^|\s)([1-9]|1[0-8])頭立\s*$/);
    if (!h || !r || !f ||
        keibaPredayDate_(h[1], h[2], h[3]) !== day ||
        h[5] !== subject[5] || Number(h[4]) !== Number(subject[4]) ||
        Number(h[6]) !== Number(subject[6])) return null;
    const race = Number(r[1]), time = h[7].padStart(2, '0') + ':' + h[8];
    const off = keibaMinutes_(time);
    if (seen.has(race) || race <= lastRace || off <= lastTime) return null;
    seen.add(race); lastRace = race; lastTime = off;
    raceStarts.push(i);
    races.push({track: h[5], race, time, field: Number(f[1]),
                receivedAt: received.toISOString()});
    i += 2;
  }
  if (!races.length || races.length > 12) return null;
  if (includeReference) {
    for (let k = 0; k < races.length; k++) {
      const block = originalLines.slice(raceStarts[k] + 3,
        k + 1 < raceStarts.length ? raceStarts[k + 1] : originalLines.length);
      races[k].reference = includeWaku ? keibaWakusokuMarkReference_(block,races[k].field) : keibaPredayMarkReference_(block, races[k].field, races[k]);
    }
  }
  return {track: subject[5], receivedAt: received.getTime(), races};
}
/** The heading names four independent mark columns: 騎, 情, ID, 前.
 * Select ONLY the fourth column (前日印). Keep equal support marks together;
 * do not use odds, other marks or a horse's name for candidate selection.
 * Optionally derive candidate-only relative percentiles from the full field's
 * 前評 values; raw values never enter the output or cache.
 * A malformed or partially read roster provides no candidate reference. */
function keibaPredayMarkReference_(lines, field, indexOutput = null) {
  if (!Number.isInteger(field) || field < 3 || field > 18) return null;
  const headings = lines.map((line, i) =>
    /^\s*騎情ID前\s+B?馬名(?:\s|$)/.test(line) ? i : -1).filter(i => i >= 0);
  if (headings.length !== 1) return null;
  // Each original mark occupies one character, including full-width blank.
  // Do not trim or normalize the row until after extracting that column.
  const pattern = /^[ 　◎○▲△注☆×]{3}([ 　◎○▲△注])[\t 　]+([1-9]|1[0-8])[\t 　]+\S+[\t 　]+(?:牡|牝|セ)[\t 　]*([0-9]{1,2})(?:[\t 　]+|$)/;
  const seen = new Set(), groups = {'◎': [], '○': [], '▲': [], '△': [], '注': []};
  const ratings = new Map();
  const canIndex = indexOutput && /前評\s*IDM/.test(lines[headings[0]]);
  for (const line of lines.slice(headings[0] + 1)) {
    if (/^\s*(?:≪推奨買い目≫|大穴激走注目馬|All Rights Reserved|配\s*信\s*:)/.test(line)) break;
    const row = pattern.exec(line);
    if (!row) continue;
    const number = Number(row[2]), age = Number(row[3]);
    if (number > field || seen.has(number) || age < 2 || age > 15) return null;
    seen.add(number);
    if (canIndex) {
      // The 前評:IDM pair is followed by the odds rank and odds value.
      // Only the first integer is used, and only a unique pair is accepted.
      const matches = [...line.matchAll(/\s(-?\d+):\s*(-?\d+)\s+-?\d+\s+-?\d+:/g)];
      if (matches.length === 1 && Number.isSafeInteger(Number(matches[0][1])))
        ratings.set(number, Number(matches[0][1]));
    }
    if (Object.prototype.hasOwnProperty.call(groups, row[1])) groups[row[1]].push(number);
  }
  if (seen.size !== field || groups['◎'].length !== 1 ||
      groups['○'].length !== 1 || groups['▲'].length !== 1) return null;
  const reference = {sourceKind: 'jrdb-preday-mark-derived-candidates',
    lead: groups['◎'][0], next: groups['○'][0], third: groups['▲'][0],
    support: [...groups['△'], ...groups['注']].sort((a,b) => a-b)};
  if (canIndex && ratings.size === field) {
    const values = [...ratings.values()];
    const candidates = [reference.lead, reference.next, reference.third, ...reference.support].sort((a,b)=>a-b);
    indexOutput.predayIndex = {method: 'preday-rating-midrank-percentile-v1', horses: candidates.map(number => {
      const value = ratings.get(number);
      const less = values.filter(v=>v<value).length, equal = values.filter(v=>v===value).length;
      return {number, index: Math.round(100 * (less + (equal - 1)/2) / (field - 1))};
    })};
  }
  return reference;
}
/** 枠速 has a single 前評 column and numbered rows, not the 前情 columns.
 * Validate every horse number before deriving the candidate group. */
function keibaWakusokuMarkReference_(lines,field) {
  if (!Number.isInteger(field)||field<3||field>18) return null;
  const headings=lines.map((line,i)=>/^\s*前評\s+B\s+馬名\s+性\s+齢\s+騎手\s+斤量\s+IDM\s+厩舎\s*$/.test(line)?i:-1).filter(i=>i>=0);
  if(headings.length!==1)return null;
  const seen=new Set(),groups={'◎':[],'○':[],'▲':[],'△':[],'注':[]};
  const pattern=/^[ \t　]*([◎○▲△注☆×]?)[ \t　]+([1-9]|1[0-8])[ \t　]+(?:B[ \t　]+)?\S+[ \t　]+(?:牡|牝|セ)[ \t　]+([0-9]{1,2})(?:[ \t　]+|$)/;
  for(const line of lines.slice(headings[0]+1)){
    if(/^\s*(?:All Rights Reserved|配\s*信\s*:)/.test(line))break;
    const row=pattern.exec(line);if(!row)continue;
    const n=Number(row[2]),age=Number(row[3]);
    if(n>field||seen.has(n)||age<2||age>15)return null;
    seen.add(n);if(Object.prototype.hasOwnProperty.call(groups,row[1]))groups[row[1]].push(n);
  }
  if(seen.size!==field||groups['◎'].length!==1||groups['○'].length!==1||groups['▲'].length!==1)return null;
  return {sourceKind:'jrdb-wakusoku-mark-derived-candidates',lead:groups['◎'][0],next:groups['○'][0],third:groups['▲'][0],
          support:[...groups['△'],...groups['注']].sort((a,b)=>a-b)};
}
const KEIBA_WAKUSOKU_SCHEMA='arc-owner-wakusoku-mark-reference-v1';
/** 想定確定 is preparation only. No horse number, rank, name or score leaves Gmail. */
function keibaSokakuCalendar_(message, requestedDay, now) {
  const from = String(message.getFrom() || '').trim().toLowerCase();
  const address = from.match(/<([^<>]+)>$/);
  if ((address ? address[1] : from) !== 'jrdb@jrdb.com') return null;
  const venue = '(札幌|函館|福島|新潟|東京|中山|中京|京都|阪神|小倉)';
  const subjectPattern = new RegExp('^\\[jrdb-news\\.\\d+\\]\\s*【想確】\\s*(20\\d{2})年\\s*(\\d{1,2})月\\s*(\\d{1,2})日[（(][月火水木金土日][）)]\\s*(\\d{1,2})回' + venue + '\\s*(\\d{1,2})日目\\s*$');
  const subject = String(message.getSubject() || '').match(subjectPattern);
  if (!subject) return null;
  const day = keibaPredayDate_(subject[1], subject[2], subject[3]);
  if (day !== requestedDay) return null;
  const received = message.getDate();
  if (!received || !Number.isFinite(received.getTime()) || received.getTime() > now.getTime()) return null;
  const lead = (Date.parse(day + 'T00:00:00Z') - Date.parse(keibaDate_(received) + 'T00:00:00Z')) / 86400000;
  if (![1,2,3].includes(lead)) return null;
  const body = String(message.getPlainBody() || '');
  if (!body || body.length > 250000) return null;
  const lines = body.split(/\r?\n/).map(line => line.trim()).filter(Boolean);
  if (lines[0] !== '■想定確定') return null;
  const headerPattern = new RegExp('^(20\\d{2})年\\s*(\\d{1,2})月\\s*(\\d{1,2})日[（(][月火水木金土日][）)]\\s*(\\d{1,2})回' + venue + '\\s*(\\d{1,2})日目\\s*([01]?\\d|2[0-3]):([0-5]\\d)\\s*発走\\s*$');
  const races = [];
  let lastTime = -1;
  for (let i=0;i<lines.length;i++) {
    if (!/^20\d{2}年/.test(lines[i]) || !lines[i].includes('発走')) continue;
    const h = lines[i].match(headerPattern);
    const r = (lines[i+1] || '').match(/^([1-9]|1[0-2])[ＲR](?:[ \t　]+[^\r\n]{1,80})?$/);
    const f = (lines[i+2] || '').match(/(?:^|\s)([芝ダ障])[^\s0-9]{0,8}(\d{3,4})M\s*([1-9]|1[0-8])頭\s*$/);
    if (!h || !r || !f || keibaPredayDate_(h[1],h[2],h[3]) !== day ||
        h[5] !== subject[5] || Number(h[4]) !== Number(subject[4]) ||
        Number(h[6]) !== Number(subject[6]) || Number(r[1]) !== races.length+1) return null;
    const time = h[7].padStart(2,'0') + ':' + h[8], off = keibaMinutes_(time), distance=Number(f[2]);
    if (off <= lastTime || distance < 800 || distance > 5000) return null;
    lastTime=off;
    races.push({track:h[5],race:Number(r[1]),time,field:Number(f[3]),
      surface:f[1]==='障'?'障害':f[1],distance,receivedAt:received.toISOString()});
    i+=2;
  }
  return races.length===12?{track:subject[5],receivedAt:received.getTime(),races}:null;
}

function keibaPredayCalendarDayAllowed_(day, now, maxLead=2) {
  if (!arcArchiveDateValid_(day, false)) return false;
  const delta = (Date.parse(day + 'T00:00:00Z') -
    Date.parse(keibaDate_(now) + 'T00:00:00Z')) / 86400000;
  return Number.isInteger(delta)&&delta>=0&&delta<=maxLead;
}
/** Authenticated, quota-bounded read of already received mail only.
 * Calendar and separate derived reference each have a private 15-minute
 * in-memory cache; no raw rows, symbols, source bodies or message IDs.
 * No new time trigger, API calls to JRDB, or forecast/record writes. */
function keibaReadPredayCalendar_(day, now, includeReference = false, includeSokaku = false, includeWaku = false) {
  const empty = {ok: true, schema: includeWaku ? KEIBA_WAKUSOKU_SCHEMA : includeSokaku ? KEIBA_SOKAKU_SCHEMA : includeReference ? KEIBA_PREDAY_REFERENCE_SCHEMA :
    KEIBA_PREDAY_CALENDAR_SCHEMA, date: day, races: []};
  const key = (includeWaku ? 'ARC_WAKUSOKU_REFERENCE_' : includeSokaku ? 'ARC_SOKAKU_CALENDAR_' : includeReference ? 'ARC_PREDAY_MARK_REFERENCE_INDEX_V1_' :
    'ARC_PREDAY_CALENDAR_') + day.replace(/-/g, '');
  const cache = CacheService.getScriptCache();
  const cached = cache.get(key);
  if (cached) return JSON.parse(cached);
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(1000)) throw new Error('Calendar busy');
  try {
    const second = cache.get(key);
    if (second) return JSON.parse(second);
    const newest = new Map(), conflict = new Set();
    const threads = GmailApp.search('from:jrdb@jrdb.com subject:' + (includeWaku?'枠速':includeSokaku?'想確':'前情') + ' newer_than:4d', 0, 24);
    let inspected = 0;
    for (const thread of threads) {
      for (const message of thread.getMessages()) {
        if (++inspected > 72) throw new Error('Calendar message limit');
        const parsed = includeSokaku ? keibaSokakuCalendar_(message, day, now) : keibaPredayCalendar_(message, day, now, includeReference, includeWaku);
        if (!parsed) continue;
        const old = newest.get(parsed.track);
        if (!old || parsed.receivedAt > old.receivedAt) {
          newest.set(parsed.track, parsed); conflict.delete(parsed.track);
        } else if (parsed.receivedAt === old.receivedAt &&
                   JSON.stringify(parsed.races) !== JSON.stringify(old.races)) {
          conflict.add(parsed.track);
        }
      }
    }
    const races = [];
    for (const [track, entry] of newest) {
      if (!conflict.has(track)) races.push(...entry.races);
    }
    if (newest.size > 3 || races.length > 36) throw new Error('Calendar race limit');
    races.sort((a,b) => KEIBA_VENUES.indexOf(a.track) - KEIBA_VENUES.indexOf(b.track) || a.race - b.race);
    const result = {...empty, races};
    if (includeReference) result.referenceCount = races.filter(r => r.reference !== null).length;
    cache.put(key, JSON.stringify(result), (includeReference||includeSokaku)?60:900);
    return result;
  } finally { lock.releaseLock(); }
}


/** Early candidate names and final mini-mail total marks, private only. */
const KEIBA_STAGE_SCHEMA='arc-owner-stage-forecast-v1';
function keibaEarlyNames_(message, day, now) {
  const edition=keibaSokakuCalendar_(message,day,now);
  if(!edition)return null;
  const rows=String(message.getPlainBody()||'').split(/\r?\n/).filter(l=>l.trim());
  const starts=rows.map((l,i)=>/^20\d{2}年.*発走\s*$/.test(l.trim())?i:-1).filter(i=>i>=0);
  if(starts.length!==12)return null;
  const out=[];
  for(let i=0;i<12;i++){
    const r=edition.races[i], block=rows.slice(starts[i]+3, starts[i+1]??rows.length);
    const h=block.findIndex(l=>/^\s*前評\s+B\s+馬名\s+性\s+齢\s+騎手\s+斤量\s+IDM\s+厩舎\s*$/.test(l));
    if(h<0)continue;
    const seen=new Set(), groups={'◎':[],'○':[],'▲':[],'△':[],'注':[]};
    const pattern=/^[\t 　]*([◎○▲注△])?[\t 　]+(?:(\d{1,2})[\t 　]+)?(?:B[\t 　]+)?([ァ-ヶー・]{1,24})[\t 　]+(?:牡|牝|セ|騙)[\t 　]+(\d{1,2})(?:[\t 　]+|$)/;
    let invalid=false;
    for(const l of block.slice(h+1)){
      const m=pattern.exec(l);
      if(!m)continue;
      if(seen.has(m[3])||Number(m[4])<2||Number(m[4])>15){invalid=true;break;}
      seen.add(m[3]);
      if(m[1])groups[m[1]].push(m[3]);
    }
    if(invalid||seen.size!==r.field||['◎','○','▲'].some(k=>groups[k].length!==1))continue;
    out.push({track:r.track,race:r.race,time:r.time,field:r.field,receivedAt:r.receivedAt,
      lead:groups['◎'][0],next:groups['○'][0],third:groups['▲'][0],
      support:[...groups['注'],...groups['△']].sort()});
  }
  return {track:edition.track,receivedAt:edition.receivedAt,rows:out};
}
function keibaFinalMini_(message,day,now){
  const sender=String(message.getFrom()||'').trim().toLowerCase(),addr=sender.match(/<([^<>]+)>$/);
  if((addr?addr[1]:sender)!=='jrdb-minig2@mailman.jrdb.com')return null;
  const subject=String(message.getSubject()||'').match(/^\[Jrdb-minig2\s+\d+\]\s+(?:\d+回)?(札幌|函館|福島|新潟|東京|中山|中京|京都|阪神|小倉)\d+日([1-9]|1[0-2])R$/i);
  if(!subject)return null;
  const stamp=message.getDate();
  if(!stamp||!Number.isFinite(stamp.getTime())||stamp>now||now-stamp>1800000||keibaDate_(stamp)!==day)return null;
  const body=String(message.getPlainBody()||'');
  if(body.length>30000)return null;
  const lines=body.split(/\r?\n/);
  const head=lines[0].trim().match(/^(札幌|函館|福島|新潟|東京|中山|中京|京都|阪神|小倉)\s+([1-9]|1[0-2])R$/);
  const clock=body.match(/([01]?\d|2[0-3]):([0-5]\d)\s*発走/);
  if(!head||head[1]!==subject[1]||head[2]!==subject[2]||!clock)return null;
  const time=clock[1].padStart(2,'0')+':'+clock[2];
  const off=Date.parse(day+'T'+time+':00+09:00'),delta=(off-stamp.getTime())/60000;
  if(!Number.isFinite(off)||delta<2||delta>30||now.getTime()>=off)return null;
  const hs=lines.map((l,i)=>/^\s*総合\s+パドック点\s*$/.test(l)?i:-1).filter(i=>i>=0);
  if(hs.length!==1)return null;
  const a={'◎':[],'○':[],'▲':[],'注':[],'△':[]},b={'◎':[],'○':[],'▲':[]};
  const seenA=new Set(),seenB=new Set();
  let paddockOnly=false;
  for(const l of lines.slice(hs[0]+1)){
    if(/^\s*(?:パドック☆|激走[：:]|馬具変[：:]|番変)/.test(l))break;
    if(!l.trim())continue;
    // A valid mail may have six total marks but fewer paddock marks.
    // Accept an empty right-hand column, never invent a paddock mark.
    const m=l.match(/^\s*([◎○▲注△])\s*(1[0-8]|[1-9])(?:[\t 　]+([◎○▲注△])\s*(1[0-8]|[1-9])(?:\s*\([^)]*\))?)?\s*$/);
    if(!m){
      // Some editions have trailing unmarked paddock-only score rows.
      // Require a blank left column and a strict numeric right column;
      // validate the horse identity but never store the raw score or mark it.
      const extra=l.match(/^[\t 　]{2,}(1[0-8]|[1-9])\s*\(-?\d{1,3}(?:\.\d{1,3})?\)\s*$/);
      if(!extra||!seenA.size||seenB.has(Number(extra[1])))return null;
      seenB.add(Number(extra[1]));paddockOnly=true;continue;
    }
    if(paddockOnly)return null;
    const x=Number(m[2]);
    if(seenA.has(x))return null;
    seenA.add(x);a[m[1]].push(x);
    if(m[3]){
      const y=Number(m[4]);
      if(seenB.has(y))return null;
      seenB.add(y);
      if(Object.prototype.hasOwnProperty.call(b,m[3]))b[m[3]].push(y);
    }
  }
  if(['◎','○','▲'].some(k=>a[k].length!==1||b[k].length!==1))return null;
  return {track:subject[1],race:Number(subject[2]),time,receivedAt:stamp.toISOString(),
    lead:a['◎'][0],next:a['○'][0],third:a['▲'][0],support:[...a['注'],...a['△']].sort((x,y)=>x-y),
    paddock:[b['◎'][0],b['○'][0],b['▲'][0]]};
}
// Full-field hot mail: the first number in the explicitly labelled 総:IDM
// column is the total rating. Compute relative midranks in memory; return
// only the actual marked candidate numbers and derived percentile integers.
function keibaFinalHotIndex_(message,day,now){
  const sender=String(message.getFrom()||'').trim().toLowerCase(),addr=sender.match(/<([^<>]+)>$/);
  if((addr?addr[1]:sender)!=='jrdb-hotg3@mailman.jrdb.com')return null;
  const subject=String(message.getSubject()||'').match(/^\[Jrdb-hotg3\s+\d+\]\s+(?:\d+回)?(札幌|函館|福島|新潟|東京|中山|中京|京都|阪神|小倉)\d+日([1-9]|1[0-2])R$/i);
  if(!subject)return null;
  const stamp=message.getDate();
  if(!stamp||!Number.isFinite(stamp.getTime())||stamp>now||now-stamp>1800000||keibaDate_(stamp)!==day)return null;
  const body=String(message.getPlainBody()||'');
  if(body.length>40000)return null;
  const lines=body.split(/\r?\n/);
  const heads=lines.map((l,i)=>/^\s*\d{4}年\d{1,2}月\d{1,2}日\s+\d+回(?:札幌|函館|福島|新潟|東京|中山|中京|京都|阪神|小倉)\d+日\s+\d{1,2}:\d{2}発走\s*$/.test(l)?i:-1).filter(i=>i>=0);
  if(heads.length!==1)return null;
  const h=lines[heads[0]].match(/^\s*(\d{4})年(\d{1,2})月(\d{1,2})日\s+\d+回(札幌|函館|福島|新潟|東京|中山|中京|京都|阪神|小倉)\d+日\s+(\d{1,2}:\d{2})発走\s*$/);
  const raceLine=String(lines[heads[0]+1]||'').match(/^\s*([0-9０-９]{1,2})[ＲR](?:\s|$)/);
  if(!h||!raceLine||h[1]+'-'+h[2].padStart(2,'0')+'-'+h[3].padStart(2,'0')!==day||
    h[4]!==subject[1]||Number(raceLine[1].replace(/[０-９]/g,c=>String(c.charCodeAt(0)-0xff10)))!==Number(subject[2]))return null;
  const time=h[5].padStart(5,'0'),off=Date.parse(day+'T'+time+':00+09:00'),delta=(off-stamp.getTime())/60000;
  if(!Number.isFinite(off)||delta<2||delta>30||now.getTime()>=off)return null;
  const header=lines.map((l,i)=>/^\s*騎情ID総\s+.*総:IDM\s/.test(l)?i:-1).filter(i=>i>=0);
  if(header.length!==1||header[0]<=heads[0])return null;
  const end=lines.findIndex((l,i)=>i>header[0]&&!l.trim());
  if(end<0)return null;
  const rows=lines.slice(header[0]+1,end);
  if(rows.length<3||rows.length>18)return null;
  const a={'◎':[],'○':[],'▲':[],'注':[],'△':[]},all=[];
  for(const [i,line] of rows.entries()){
    const horse=line.match(/^([◎○▲注△☆　 ]{4})\s*(1[0-8]|[1-9])(?=[B*?@ 　\t])/);
    // Exactly one numeric pair in this column; missing/withdrawn rows
    // invalidate this optional projection rather than invent a number.
    const pair=[...line.matchAll(/\s(-?\d{1,3}):\s*(-?\d{1,3})(?=\s)/g)];
    if(!horse||Number(horse[2])!==i+1||pair.length!==1)return null;
    const n=Number(horse[2]),rating=Number(pair[0][1]),mark=horse[1][3];
    all.push({n,rating});
    if(Object.prototype.hasOwnProperty.call(a,mark))a[mark].push(n);
  }
  if(['◎','○','▲'].some(k=>a[k].length!==1))return null;
  const support=[...a['注'],...a['△']].sort((x,y)=>x-y);
  const candidates=[a['◎'][0],a['○'][0],a['▲'][0],...support].sort((x,y)=>x-y);
  const horses=candidates.map(n=>{
    const x=all[n-1].rating,less=all.filter(r=>r.rating<x).length,tied=all.filter(r=>r.rating===x).length;
    return {number:n,index:Math.floor(100*(less+(tied-1)/2)/(all.length-1)+0.5)};
  });
  return {track:subject[1],race:Number(subject[2]),time,receivedAt:stamp.toISOString(),lead:a['◎'][0],next:a['○'][0],third:a['▲'][0],support,
    finalIndex:{method:'final-total-midrank-percentile-v1',field:all.length,receivedAt:stamp.toISOString(),horses}};
}
function keibaReadStageForecast_(day,now){
  const cache=CacheService.getScriptCache(),key='ARC_STAGE_EARLY_'+day.replace(/-/g,'');
  let early=null;
  try{const value=cache.get(key);if(value)early=JSON.parse(value);}catch(_){}
  if(!Array.isArray(early)){
    const editions={};
    for(const thread of GmailApp.search('from:jrdb@jrdb.com subject:想確 newer_than:4d',0,24)){
      for(const msg of thread.getMessages()){
        const e=keibaEarlyNames_(msg,day,now);
        if(e&&(!editions[e.track]||e.receivedAt>editions[e.track].receivedAt))editions[e.track]=e;
      }
    }
    early=Object.values(editions).flatMap(e=>e.rows);
    cache.put(key,JSON.stringify(early),60);
  }
  const latest={};
  if(day===keibaDate_(now)){
    for(const thread of GmailApp.search('from:jrdb-minig2@mailman.jrdb.com newer_than:1d',0,80)){
      for(const msg of thread.getMessages()){
        const r=keibaFinalMini_(msg,day,now);
        if(!r)continue;
        const k=r.track+':'+r.race;
        if(!latest[k]||r.receivedAt>latest[k].receivedAt)latest[k]=r;
      }
    }
  }
  // Read HOT only when a current mini has already established the final
  // marks. Attach the optional percentile only when the complete marks,
  // race time and close receipt timestamps agree.
  const hotLatest={};
  if(Object.keys(latest).length){
    for(const thread of GmailApp.search('from:jrdb-hotg3@mailman.jrdb.com newer_than:1d',0,80)){
      for(const msg of thread.getMessages()){
        const r=keibaFinalHotIndex_(msg,day,now);
        if(!r)continue;
        const k=r.track+':'+r.race;
        if(latest[k]&&(!hotLatest[k]||r.receivedAt>hotLatest[k].receivedAt))hotLatest[k]=r;
      }
    }
  }
  for(const [k,r] of Object.entries(latest)){
    const h=hotLatest[k];
    if(h&&r.time===h.time&&r.lead===h.lead&&r.next===h.next&&r.third===h.third&&
      JSON.stringify(r.support)===JSON.stringify(h.support)&&
      Math.abs(Date.parse(r.receivedAt)-Date.parse(h.receivedAt))<=120000)
      r.finalIndex=h.finalIndex;
  }
  return {ok:true,schema:KEIBA_STAGE_SCHEMA,date:day,early,final:Object.values(latest)};
}

/** Explicit one-time opt-in; reuses the existing Sheets scope and mail trigger.
 * A dedicated local HMAC key does not replace the bridge token or old archive keys. */
function enableArcReferenceArchive() {
  authorizeArcRaceSheets();
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(5000)) throw new Error('Archive busy');
  try {
    const props = PropertiesService.getScriptProperties();
    if (!props.getProperty('KEIBA_BRIDGE_TOKEN')) throw new Error('Bridge not configured');
    if (!props.getProperty('ARC_REFERENCE_ARCHIVE_KEY'))
      props.setProperty('ARC_REFERENCE_ARCHIVE_KEY', (Utilities.getUuid()+Utilities.getUuid()).replace(/-/g,''));
    props.setProperty('ARC_REFERENCE_ARCHIVE_ENABLED','1');
  } finally { lock.releaseLock(); }
}
function arcReferenceSign_(snapshot) {
  const key = PropertiesService.getScriptProperties().getProperty('ARC_REFERENCE_ARCHIVE_KEY');
  if (!key || key.length < 32) throw new Error('Reference signing key unavailable');
  return Utilities.computeHmacSha256Signature(JSON.stringify(snapshot),key,Utilities.Charset.UTF_8)
    .map(b=>(b+256)%256).map(b=>b.toString(16).padStart(2,'0')).join('');
}
function keibaReferenceFormation_(ref) {
  if (!ref || !Array.isArray(ref.support)) return null;
  let first=[ref.lead,ref.next];
  const third=[...first,ref.third,...ref.support];
  if(third.length<3||third.length>18||new Set(third).size!==third.length||
     third.some(n=>!Number.isInteger(n)||n<1||n>18))return null;
  let second=third.slice();
  const count=()=>first.reduce((sum,a)=>sum+second.reduce((s,b)=>s+third.filter(c=>a!==b&&a!==c&&b!==c).length,0),0);
  if(count()>48)second=second.slice(0,3);
  if(count()>48)first=first.slice(0,1);
  const points=count();
  return points>=1&&points<=48?{first,second,third,points}:null;
}
// Same bounded candidate-only research policy as the OWNER preview.
function keibaAdaptiveReferenceFormation_(base,info){
 if(info?.kind!=='preday-mail-index'||!Array.isArray(base?.third)||
    base.third.length<3||base.third.length>18||new Set(base.third).size!==base.third.length||
    base.third.some(n=>!Number.isInteger(n)||n<1||n>18)||
    ![base.first,base.second].every(a=>Array.isArray(a)&&a.length>=1&&new Set(a).size===a.length&&a.every(n=>base.third.includes(n))))return null;
 const indices=info.hasFinal?info.finalHorses:info.horses;
 if(!Array.isArray(indices)||indices.length!==base.third.length)return null;
 const scored=new Map();
 for(const h of indices){
  if(!h||!base.third.includes(h.number)||scored.has(h.number)||
     !Number.isInteger(h.index)||h.index<0||h.index>100)return null;
  scored.set(h.number,h.index);
 }
 const order=[...base.third].sort((a,b)=>scored.get(b)-scored.get(a));
 const scores=order.map(n=>scored.get(n)),n=order.length;
 const complete=size=>size===n||scores[size-1]>scores[size];
 // A single-horse experimental axis requires a distinct leader, explicit
 // lead mark, and a wide relative-rank gap. For final data also demand
 // agreement with the preday leader and a paddock mention.
 const pre=Array.isArray(info.horses)?info.horses:[];
 const preLead=pre.find(h=>h?.number===order[0]);
 const corroborated=!info.hasFinal||(preLead&&Number.isInteger(preLead.index)&&
  preLead.index>=90&&pre.every(h=>h.number===order[0]||h.index<preLead.index)&&
  Array.isArray(info.paddock)&&info.paddock.includes(order[0]));
 const single=scores[0]>=90&&scores[0]-scores[1]>=20&&order[0]===base.third[0]&&corroborated;
 const closeThree=scores[2]>=80&&scores[0]-scores[2]<=12;
 let first=single?1:((!complete(2)||closeThree)&&complete(3)?3:2);
 if(!complete(first))return null; // Never divide a tied winner group.
 // Keep all marked horses for third place. For second, concentrate on
 // B-or-better reference ranks, with at least one additional tier if possible.
 // Single-axis proposals keep the broader marked group to avoid over-narrowing.
 const desired=first===1?n:Math.min(n,Math.max(first+1,4,scores.filter(x=>x>=70).length));
 const options=[];
 for(let second=Math.max(3,first);second<=n;second++){
  if(!complete(second))continue;
  const points=first*(second-1)*(n-2);
  if(points>=1&&points<=48)options.push({second,points});
 }
 if(!options.length)return null;
 // Do not pad to a fixed 40. Choose nearest whole score tier, avoiding
 // a whole tier in the usual 30–40 range when equally close, otherwise the smaller stake.
 options.sort((a,b)=>Math.abs(a.second-desired)-Math.abs(b.second-desired)||Number(b.points>=30&&b.points<=40)-Number(a.points>=30&&a.points<=40)||a.points-b.points);
 const chosen=options[0];
 const draft={first:order.slice(0,first),second:order.slice(0,chosen.second),
  third:order,points:chosen.points};
 const tickets=f=>new Set(f.first.flatMap(a=>f.second.flatMap(b=>f.third.filter(c=>a!==b&&a!==c&&b!==c).map(c=>[a,b,c].join(':')))));
 const original=tickets(base),trial=tickets(draft);
 if(trial.size!==draft.points||trial.size===original.size&&[...trial].every(t=>original.has(t)))return null;
 return draft;
}

function keibaReferenceReceipt_(kind, day, row, now, preday = null) {
  const final=kind==='referenceFinal';
  if(!ARC_REFERENCE_KINDS.includes(kind)||!row||!KEIBA_VENUES.includes(row.track)||
    !Number.isInteger(row.race)||row.race<1||row.race>12||
    !/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(row.time))return null;
  const off=new Date(day+'T'+row.time+':00+09:00'),received=new Date(row.receivedAt);
  if(!Number.isFinite(off.valueOf())||!Number.isFinite(received.valueOf())||
    now>=off||received>now||received>=off||keibaDate_(off)!==day)return null;
  if(final ? (keibaDate_(received)!==day||off-received<120000||off-received>1800000)
    : (!row.reference||row.reference.sourceKind!=='jrdb-preday-mark-derived-candidates'||
       ![1,2].includes((Date.parse(day+'T00:00:00Z')-Date.parse(keibaDate_(received)+'T00:00:00Z'))/86400000)))return null;
  const formation=keibaReferenceFormation_(final?row:row.reference);
  if(!formation)return null;
  const field=final?(row.finalIndex?.field??null):row.field;
  if(field!==null&&(!Number.isInteger(field)||field<3||field>18||formation.third.some(n=>n>field)))return null;
  const snapshot={version:'arc-mail-reference-receipt-v1',date:day,track:row.track,race:row.race,
    sourceKind:final?'jrdb-final-reference-locked':'jrdb-preday-reference-locked',
    lockedAt:now.toISOString(),scheduledOffAt:off.toISOString(),receivedAt:received.toISOString(),
    field,formation,referenceOnly:true,formalScoreReady:false,officialJraVerified:false,actualPurchase:false};
  if(final){
    if(!Array.isArray(row.paddock)||row.paddock.length!==3||new Set(row.paddock).size!==3||
      row.paddock.some(n=>!Number.isInteger(n)||n<1||n>(field??18)))return null;
    snapshot.paddock=row.paddock.slice();
  }
  const p=final?row.finalIndex:row.predayIndex;
  const method=final?'final-total-midrank-percentile-v1':'preday-rating-midrank-percentile-v1';
  const expected=formation.third.slice().sort((a,b)=>a-b);
  if(p?.method===method&&Array.isArray(p.horses)&&p.horses.length===expected.length&&
    p.horses.every((h,i)=>h&&h.number===expected[i]&&Number.isInteger(h.index)&&h.index>=0&&h.index<=100)){
    snapshot.index={method,horses:p.horses.map(h=>({number:h.number,index:h.index}))};
    if(final)snapshot.index.receivedAt=p.receivedAt;
  }
  if(snapshot.index){
    // For a final single-horse proposal, corroboration must come from a
    // verified existing pre-off preday receipt, not a post-race reconstruction.
    const prior=final&&preday?.track===row.track&&preday?.race===row.race&&
      preday?.date===day&&Date.parse(preday.lockedAt)<=now.getTime()&&
      preday?.field===field&&preday?.scheduledOffAt===snapshot.scheduledOffAt
      ?preday.index?.horses:undefined;
    const adaptive=keibaAdaptiveReferenceFormation_(formation,{
      kind:'preday-mail-index',hasFinal:final,horses:final?prior:snapshot.index.horses,
      finalHorses:final?snapshot.index.horses:undefined,paddock:snapshot.paddock});
    if(adaptive)snapshot.adaptive={version:'arc-mail-adaptive-v1',formation:adaptive};
  }
  return {snapshot,signature:arcReferenceSign_(snapshot)};
}
/** Extract only still-prestart final candidates from messages already read by
 * the legacy polling trigger. No extra mini/HOT searches are necessary. */
function keibaReferenceFinalRows_(day, now, messages) {
  function latest(list, parse) {
    const rows=new Map(),conflicts=new Set();
    for(const message of list){
      const r=parse(message,day,now);
      if(!r)continue;
      const k=r.track+':'+r.race,old=rows.get(k);
      if(!old||r.receivedAt>old.receivedAt){rows.set(k,r);conflicts.delete(k);}
      else if(r.receivedAt===old.receivedAt&&JSON.stringify(r)!==JSON.stringify(old))conflicts.add(k);
    }
    for(const k of conflicts)rows.delete(k);
    return rows;
  }
  const mini=latest(messages.mini,keibaFinalMini_),hot=latest(messages.hot,keibaFinalHotIndex_);
  const out=[];
  for(const [k,r] of mini){
    const h=hot.get(k);
    if(h&&r.time===h.time&&r.lead===h.lead&&r.next===h.next&&r.third===h.third&&
      JSON.stringify(r.support)===JSON.stringify(h.support)&&
      Math.abs(Date.parse(r.receivedAt)-Date.parse(h.receivedAt))<=120000)
      out.push({...r,finalIndex:h.finalIndex});
    // Leave room for a matching HOT edition, but preserve the verified mini
    // alone if the scheduled start is approaching. Never substitute guesses.
    else if(Date.parse(day+'T'+r.time+':00+09:00')-now.getTime()<=240000)out.push(r);
  }
  return out;
}
function keibaCaptureReferenceArchives_(day, messages) {
  const cache=CacheService.getScriptCache(), now=new Date();
  if(keibaDate_(now)!==day)return;
  // If storage permission was revoked, do not interfere with the old reader.
  try{
    const auth=ScriptApp.getAuthorizationInfo(ScriptApp.AuthMode.FULL,[ARC_SHEETS_SCOPE]);
    if(auth.getAuthorizationStatus()!==ScriptApp.AuthorizationStatus.NOT_REQUIRED)return;
  }catch(_){return;}
  function capture(kind, rows, previous = new Map()) {
    const prefix='ARC_REF_CAPTURE_'+kind+'_'+day.replace(/-/g,'')+'_';
    const receipts=[];
    for(const row of rows){
      const key=prefix+row.track+row.race;
      if(cache.get(key))continue;
      const receipt=keibaReferenceReceipt_(kind,day,row,new Date(),previous.get(row.track+':'+row.race));
      if(receipt)receipts.push(receipt);
    }
    if(!receipts.length)return;
    const saved=arcArchiveWrite_(kind,day,receipts);
    if(!saved)return;
    for(const r of saved)cache.put(prefix+r.snapshot.track+r.snapshot.race,'1',900);
  }
  // Prioritize the short final-mail window. The prior-day source is
  // separately polled at most once per 15 minutes, not once per race.
  try{
    const rows=keibaReferenceFinalRows_(day,now,messages);
    const previous=new Map();
    if(rows.some(r=>r.finalIndex)){
      try{
        for(const r of arcArchiveRead_('referencePreday',day))
          previous.set(r.snapshot.track+':'+r.snapshot.race,r.snapshot);
      }catch(_){console.warn('ARC_REFERENCE_CAPTURE=preday_corroboration_unavailable');}
    }
    capture('referenceFinal',rows,previous);
  }
  catch(_){console.warn('ARC_REFERENCE_CAPTURE=final_unavailable');}
  const check='ARC_REF_PREDAY_SCAN_'+day.replace(/-/g,'');
  if(!cache.get(check)){
    try{
      const p=keibaReadPredayCalendar_(day,new Date(),true,false,false);
      capture('referencePreday',p.races);
      cache.put(check,'1',900);
    }catch(_){console.warn('ARC_REFERENCE_CAPTURE=preday_unavailable');}
  }
}

/** Private POST reader for the authenticated Render backend. */
function doPost(e) {
  let outgoing = {ok: false};
  // Private execution-log labels only; never log secrets, mail, or request data.
  let check = 'request_invalid';
  try {
    if (!e || !e.postData || String(e.postData.contents || '').length > 250000)
      throw new Error('Bad request');
    const body = JSON.parse(e.postData.contents);
    const properties = PropertiesService.getScriptProperties();
    const token = properties.getProperty('KEIBA_BRIDGE_TOKEN');
    check = 'secret_missing';
    if (!token || token.length < 32) throw new Error('Unauthorized');
    check = 'token_mismatch';
    if (!keibaSecureCompare_(body.token, token)) throw new Error('Unauthorized');
    check = 'action_invalid';
    if (!['read', 'preday_calendar', 'preday_mark_reference', 'sokaku_calendar', 'wakusoku_reference', 'stage_forecasts', 'archive_read', 'archive_write', 'mail_result_review', 'allocation_readiness'].includes(body.action))
      throw new Error('Unauthorized');
    if (body.action === 'allocation_readiness') {
      // Authenticated capability and existing successful mail-poll timestamp.
      // Do not read Gmail, Sheets, archive rows, trigger state, or modify any property.
      if(Object.keys(body).sort().join(',')!=='action,token')throw new Error('Bad capability request');
      check='allocation_readiness';
      const lastCheck=properties.getProperty('KEIBA_MAIL_LAST_CHECK');
      // Only the fixed minute timestamp already recorded by syncKeibaMail.
      const mailLastCheck=typeof lastCheck==='string'&&/^20\d{2}-\d{2}-\d{2} (?:09|1[0-6]):[0-5]\d$/.test(lastCheck)?lastCheck:null;
      return ContentService.createTextOutput(JSON.stringify({
        ok:true,schema:'arc-allocation-readiness-v1',
        allocationVersion:'arc-same-budget-allocation-1',
        resultMailEnabled:properties.getProperty('ARC_MAIL_RESULT_REVIEW_ENABLED')==='1',
        mailLastCheck:mailLastCheck,
        gmailReads:0,archiveReads:0,writes:0
      })).setMimeType(ContentService.MimeType.JSON);
    }
    if (body.action === 'mail_result_review') {
      if(Object.keys(body).sort().join(',')!=='action,date,token')throw new Error('Bad result mail request');
      check='result_mail_review';
      const report=arcResultMailComparison_(body.date,new Date());
      return ContentService.createTextOutput(JSON.stringify(report)).setMimeType(ContentService.MimeType.JSON);
    }
    if (body.action === 'stage_forecasts') {
      const now = new Date();
      if(Object.keys(body).sort().join(',')!=='action,date,token'||!keibaPredayCalendarDayAllowed_(body.date,now,3))throw new Error('Bad stage date');
      return ContentService.createTextOutput(JSON.stringify(keibaReadStageForecast_(body.date,now))).setMimeType(ContentService.MimeType.JSON);
    }
    if (['preday_calendar','preday_mark_reference','sokaku_calendar','wakusoku_reference'].includes(body.action)) {
      check = 'preday_calendar_invalid';
      const now = new Date();
      if (Object.keys(body).sort().join(',') !== 'action,date,token' ||
          !keibaPredayCalendarDayAllowed_(body.date, now, body.action==='sokaku_calendar'?3:2)) throw new Error('Bad calendar date');
      check = 'preday_calendar_read';
      return ContentService.createTextOutput(JSON.stringify(keibaReadPredayCalendar_(body.date, now,
        (body.action === 'preday_mark_reference'||body.action==='wakusoku_reference'), body.action === 'sokaku_calendar',body.action==='wakusoku_reference')))
        .setMimeType(ContentService.MimeType.JSON);
    }
    if (body.action !== 'read') {
      check = 'archive_request_invalid';
      if (!ARC_ARCHIVE_KINDS.includes(body.kind)) throw new Error('Bad archive kind');
      // Only the owner's existing Gmail trigger may create these records.
      if (ARC_REFERENCE_KINDS.includes(body.kind) && body.action !== 'archive_read')
        throw new Error('Reference archive is trigger-only');
      if (!arcArchiveDateValid_(body.date, body.kind === 'research79'))
        throw new Error('Bad archive date');
      check = 'archive_sheets_authorization';
      const auth = ScriptApp.getAuthorizationInfo(ScriptApp.AuthMode.FULL, [ARC_SHEETS_SCOPE]);
      if (auth.getAuthorizationStatus() !== ScriptApp.AuthorizationStatus.NOT_REQUIRED)
        return ContentService.createTextOutput(JSON.stringify({
          ok: false, schema: ARC_ARCHIVE_SCHEMA, kind: body.kind, date: body.date,
          code: 'archive_sheets_authorization_required',
        })).setMimeType(ContentService.MimeType.JSON);
      check = 'archive_storage';
      const receipts = body.action === 'archive_write'
        ? arcArchiveWrite_(body.kind, body.date, body.receipts)
        : arcArchiveRead_(body.kind, body.date);
      outgoing = receipts === null
        ? {ok: false, schema: ARC_ARCHIVE_SCHEMA, kind: body.kind, date: body.date,
           code: 'archive_deadline_passed'}
        : arcArchiveReply_(body.kind, body.date, receipts);
      return ContentService.createTextOutput(JSON.stringify(outgoing))
        .setMimeType(ContentService.MimeType.JSON);
    }
    check = 'date_invalid';
    if (!arcArchiveDateValid_(body.date, false)) throw new Error('Unauthorized');
    check = 'date_mismatch';
    if (body.date !== keibaDate_(new Date())) throw new Error('Unauthorized');
    check = 'stored_notes_invalid';
    const key = 'KEIBA_MAIL_DAY_' + body.date.replace(/-/g, '');
    const store = JSON.parse(properties.getProperty(key) || '{}');
    const races = Object.values(store.records || {}).filter(r =>
      KEIBA_VENUES.includes(r.track) && Number.isInteger(r.race) &&
      r.race >= 1 && r.race <= 12 &&
      /^\d\d:\d\d$/.test(r.time) && /^\d\d:\d\d$/.test(r.observedAt) &&
      keibaMinutes_(r.observedAt) < keibaMinutes_(r.time) - 1 &&
      ['良', '稍重', '重', '不良', '未確認'].includes(r.ground) &&
      Array.isArray(r.paddock) && r.paddock.length >= 1 &&
      r.paddock.length <= 5 &&
      r.paddock.every(n => Number.isInteger(n) && n > 0 && n <= 18)
    ).slice(0, 36);
    outgoing = {schema: KEIBA_SCHEMA, date: body.date, races: races};
  } catch (_) {
    // Coarse private log only. Never echo auth inputs or source material.
    console.warn('KEIBA_BRIDGE_CHECK=' + check);
  }
  return ContentService.createTextOutput(JSON.stringify(outgoing))
    .setMimeType(ContentService.MimeType.JSON);
}


/**
 * Result-mail comparison: optional, read-only inside the owner's Google account.
 * No mail text, raw JRDB indices, horse names, result combinations or odds leave GAS.
 * Only a coarse derived coverage reason accompanies the existing result metrics.
 * A unique non-refund result must agree with the first three finish rows.
 * The projection is research only and never certifies JRA settlement.
 */
function arcResultSubject_(subject) {
  const m=String(subject||'').normalize('NFKC').match(/^\[jrdb-news\.\d+\]\s*【成績】\s*(20\d\d)年\s*(\d{1,2})月\s*(\d{1,2})日\s*\([日月火水木金土]\)\s*(\d+)回(札幌|函館|福島|新潟|東京|中山|中京|京都|阪神|小倉)\s*(\d+)日目\s*$/i);
  if(!m)return null;
  const day=m[1]+'-'+m[2].padStart(2,'0')+'-'+m[3].padStart(2,'0');
  return arcArchiveDateValid_(day,false)?{day,meeting:Number(m[4]),track:m[5],meetingDay:Number(m[6])}:null;
}
function arcResultMailRows_(body,meta,received) {
  const lines=String(body||'').normalize('NFKC').split(/\r?\n/);
  if(lines.length>1800||!Number.isFinite(received))return [];
  const header=/^\s*(20\d\d)年\s*(\d{1,2})月\s*(\d{1,2})日\s*\([日月火水木金土]\)\s*(\d+)回(札幌|函館|福島|新潟|東京|中山|中京|京都|阪神|小倉)\s*(\d+)日目\s*([01]?\d|2[0-3]):([0-5]\d)発走\s*$/;
  const raceLine=/^\s*([1-9]|1[0-2])R(?:\s|$)/;
  const payoutLine=/^\s*3連単\s*:\s*(\d{1,2})\s*-\s*(\d{1,2})\s*-\s*(\d{1,2})\s+([0-9,]+)円\s*$/;
  const finishLine=/^\s*[◎○▲注△☆×\s]*([1-9]|1[0-8])\s+\|\s*([1-8])\s*\|\s*(\d{1,2})(?:\s|$)/;
  const found=new Map(),duplicates=new Set();
  let part=null;
  function finish(){
    if(!part||!part.race)return;
    const key=part.race;
    if(found.has(key)||duplicates.has(key)){found.delete(key);duplicates.add(key);return;}
    duplicates.add(key);
    if(!part.valid||part.refund||part.payouts.length!==1||!part.table||!part.payoutHeader)return;
    const order=[1,2,3].map(n=>part.finish[n]?.length===1?part.finish[n][0]:null);
    const paid=part.payouts[0];
    if(order.some(n=>n===null)||new Set(order).size!==3||order.some((n,i)=>n!==paid.order[i]))return;
    found.set(key,{race:key,track:meta.track,off:part.off,received,order,amount:paid.amount});
  }
  for(const line of lines){
    const m=line.match(header);
    if(m){
      finish();
      const d=m[1]+'-'+m[2].padStart(2,'0')+'-'+m[3].padStart(2,'0');
      const off=Date.parse(d+'T'+m[7].padStart(2,'0')+':'+m[8]+':00+09:00');
      part={valid:d===meta.day&&Number(m[4])===meta.meeting&&m[5]===meta.track&&Number(m[6])===meta.meetingDay&&Number.isFinite(off)&&off<received,
        off,race:null,table:false,payoutHeader:false,refund:false,finish:{},payouts:[]};
      continue;
    }
    if(!part)continue;
    const r=line.match(raceLine);
    if(r){if(part.race!==null)part.valid=false;else part.race=Number(r[1]);continue;}
    if(!part.race)continue;
    // Fail closed for withdrawals, dead heats, refund/non-runners and unusual results.
    if(/返還|同着|不成立|取消|除外|競走中止|失格/.test(line)&&!part.payoutHeader)part.refund=true;
    if(/^\s*IDM本\s+着\s+枠\s+馬\s+馬名/.test(line)){part.table=true;continue;}
    if(/払戻情報/.test(line)){part.payoutHeader=true;continue;}
    if(part.payoutHeader){
      if(/^\s*3連単\s*:/.test(line)){
        const p=line.match(payoutLine);
        if(!p){part.valid=false;continue;}
        const order=p.slice(1,4).map(Number),amount=Number(p[4].replace(/,/g,''));
        if(order.some(n=>n<1||n>18)||new Set(order).size!==3||!Number.isSafeInteger(amount)||amount<100||amount>1000000000||amount%10!==0){part.valid=false;continue;}
        part.payouts.push({order,amount});
      }
      if(/^\s*(?:返還|不成立|同着)/.test(line))part.refund=true;
    }else if(part.table){
      const p=line.match(finishLine);
      if(p){const n=Number(p[1]),horse=Number(p[3]);if(horse<1||horse>18){part.valid=false;continue;}
        (part.finish[n]||(part.finish[n]=[])).push(horse);}
    }
  }
  finish();
  return [...found.values()];
}
// Same-budget research only. The order uses the frozen first/second/third
// indices lexicographically; results do not determine the allocation.
function arcAllocationUnits_(tickets, rank, cap) {
  const score=t=>t.map(n=>rank.get(n));
  const compare=(a,b)=>b[0]-a[0]||b[1]-a[1]||b[2]-a[2];
  const sorted=tickets.map(t=>({ticket:t,score:score(t)})).sort((a,b)=>compare(a.score,b.score));
  const units=sorted.map((_,i)=>Math.min(cap,Math.max(0,sorted.length-i*cap)));
  for(let i=1;i<sorted.length;i++)
    if(units[i-1]!==units[i]&&compare(sorted[i-1].score,sorted[i].score)===0)return null;
  return sorted.map((row,i)=>({ticket:row.ticket,units:units[i]}));
}
function arcAllocationStudy_(tickets,index,result) {
  const version='arc-same-budget-allocation-1';
  const held=status=>({version,status,cap200:null,cap300:null});
  if(!index||!['preday-rating-midrank-percentile-v1','final-total-midrank-percentile-v1'].includes(index.method)||
    !Array.isArray(index.horses)||index.horses.length>18||index.horses.some(h=>!h||
    !Number.isInteger(h.number)||h.number<1||h.number>18||!Number.isInteger(h.index)||h.index<0||h.index>100))
    return held('missing_index');
  const rank=new Map(index.horses.map(h=>[h.number,h.index]));
  if(rank.size!==index.horses.length||tickets.some(t=>t.some(n=>!rank.has(n))))return held('missing_index');
  const a=arcAllocationUnits_(tickets,rank,2),b=arcAllocationUnits_(tickets,rank,3);
  if(!a||!b)return held('rank_tie');
  const summary=allocation=>{
    const match=allocation.find(row=>row.ticket.every((n,i)=>n===result.order[i]));
    const units=match?.units||0;
    return {points:allocation.filter(row=>row.units>0).length,candidateHit:units>0,
      candidateReturnedYen:units*result.amount};
  };
  return {version,status:'compared',cap200:summary(a),cap300:summary(b)};
}
function arcResultPlan_(formation, result, off, locked, index = null) {
  if(!formation||![formation.first,formation.second,formation.third].every(a=>Array.isArray(a)&&a.length&&new Set(a).size===a.length&&a.every(n=>Number.isInteger(n)&&n>=1&&n<=18)))throw new Error('Invalid saved reference plan');
  // Use only horses that appear in a valid distinct-horse frozen ticket.
  // Classify locally; the outgoing projection never contains actual finish rows.
  const tickets=[];
  for(const a of formation.first)for(const b of formation.second)for(const c of formation.third)
    if(a!==b&&a!==c&&b!==c)tickets.push([a,b,c]);
  const points=tickets.length;
  if(points!==formation.points||points<1||points>48)throw new Error('Invalid saved reference points');
  const value={points,status:'result_pending',candidateHit:null,candidateReturnedYen:null,coverageReason:null};
  if(!result||!Number.isFinite(off)||!Number.isFinite(locked)||locked>=off||off!==result.off||result.received<=off)return value;
  const [a,b,c]=result.order, hit=tickets.some(t=>t[0]===a&&t[1]===b&&t[2]===c);
  const pool=new Set(tickets.flat()),first=new Set(tickets.map(t=>t[0]));
  const coverageReason=hit?'hit':![a,b,c].every(n=>pool.has(n))?'candidate_missing':
    !first.has(a)?'winner_missing':'order_missing';
  return {points,status:'candidate_compared',candidateHit:hit,candidateReturnedYen:hit?result.amount:0,coverageReason,
    allocationStudy:arcAllocationStudy_(tickets,index,result)};
}
function arcResultMailComparison_(day,now) {
  // Requires explicit owner opt-in. Read-only; no trigger changes or record writes.
  if(PropertiesService.getScriptProperties().getProperty('ARC_MAIL_RESULT_REVIEW_ENABLED')!=='1')
    return {ok:false,schema:'arc-mail-result-comparison-v1',date:day,code:'disabled'};
  const today=keibaDate_(now),delta=(Date.parse(today)-Date.parse(day))/86400000;
  if(!arcArchiveDateValid_(day,false)||!Number.isInteger(delta)||delta<0||delta>366)
    throw new Error('Bad result mail date');
  const pre=arcArchiveRead_('referencePreday',day), fin=arcArchiveRead_('referenceFinal',day);
  const rows=new Map();
  for(const [stage,receipts] of [['preday',pre],['final',fin]])
    for(const receipt of receipts){
      const s=receipt.snapshot,key=s.track+':'+s.race;
      if(!rows.has(key))rows.set(key,{track:s.track,race:s.race,preday:null,final:null});
      if(rows.get(key)[stage]!==null)throw new Error('Duplicate saved race');
      rows.get(key)[stage]=s;
    }
  const results=new Map(),venueVersions=new Map(),venueConflicts=new Set();
  if(rows.size){
    const start=Math.floor(Date.parse(day+'T00:00:00+09:00')/1000),end=start+2*86400;
    const threads=GmailApp.search('from:jrdb@jrdb.com subject:成績 after:'+start+' before:'+end,0,30);
    if(threads.length>=30)throw new Error('Ambiguous result messages');
    let seen=0;
    for(const thread of threads)for(const message of thread.getMessages()){
      if(++seen>80)throw new Error('Too many result messages');
      const sender=String(message.getFrom()||'').trim().toLowerCase(),addr=sender.match(/<([^<>]+)>$/);
      if((addr?addr[1]:sender)!=='jrdb@jrdb.com')continue;
      const meta=arcResultSubject_(message.getSubject()),received=message.getDate().valueOf();
      if(!meta||meta.day!==day||received<start*1000||received>=end*1000||received>now.valueOf())continue;
      const parsed=arcResultMailRows_(message.getPlainBody(),meta,received);
      const version=JSON.stringify(parsed.map(r=>[r.race,r.off,r.order,r.amount]).sort((a,b)=>a[0]-b[0]));
      if(venueVersions.has(meta.track)&&venueVersions.get(meta.track)!==version)venueConflicts.add(meta.track);
      venueVersions.set(meta.track,version);
      for(const r of parsed)results.set(r.track+':'+r.race,r);
    }
  }
  const output=[];
  for(const row of rows.values()){
    const projected={track:row.track,race:row.race,preday:null,final:null};
    const result=venueConflicts.has(row.track)?null:results.get(row.track+':'+row.race);
    for(const stage of ['preday','final']){
      const s=row[stage];if(!s)continue;
      const off=Date.parse(s.scheduledOffAt),locked=Date.parse(s.lockedAt);
      const p=arcResultPlan_(s.formation,result,off,locked,s.index);
      // Only points, hit flags, derived returns and coarse coverage/research summaries leave GAS.
      if(s.adaptive)p.adaptive=arcResultPlan_(s.adaptive.formation,result,off,locked,s.index);
      projected[stage]=p;
    }
    output.push(projected);
  }
  return {ok:true,schema:'arc-mail-result-comparison-v1',date:day,source:'jrdb_result_mail',
    savedCounts:{preday:pre.length,final:fin.length},races:output};
}
function enableArcResultMailReview(){
  PropertiesService.getScriptProperties().setProperty('ARC_MAIL_RESULT_REVIEW_ENABLED','1');
}
function disableArcResultMailReview(){
  PropertiesService.getScriptProperties().deleteProperty('ARC_MAIL_RESULT_REVIEW_ENABLED');
}
