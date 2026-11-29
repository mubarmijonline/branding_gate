/*
 * "Waiting on": who an approval is stopped at now (Beshoy, 2026-11-29).
 *
 * Every approval queue row carries `waiting_on` from the server
 * (waiting_on() in branding_gate.py): the people who decide at its current
 * stage, each with their role, `direct` when it is the requester's reporting
 * line (first is the direct manager, the rest may sign above them), and
 * `mine` when the viewer is one of them. This turns it into one line.
 */
(function () {
    'use strict';
    function esc(s) {
        return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
            return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c];
        });
    }
    function person(p, note) {
        var role = [p.role, note].filter(Boolean);
        return (p.me ? '<b>you</b>' : '<b data-no-i18n>' + esc(p.name) + '</b>') +
            (role.length ? ' <small>(' + role.map(function (r) { return '<span>' + esc(r) + '</span>'; }).join(', ') + ')</small>' : '');
    }
    window.bgWaitingOn = function (w) {
        if (!w || !w.people || !w.people.length) return '';
        var first = w.people[0], rest = w.people.slice(1), html;
        if (w.direct) {
            html = person(first, 'direct manager');
            if (rest.length) html += ' <span class="bg-wo-also"><span>or above:</span> ' + rest.map(function (p) { return person(p); }).join(', ') + '</span>';
        } else {
            html = w.people.map(function (p) { return person(p); }).join(' <span>or</span> ');
        }
        return '<span class="bg-wo' + (w.mine ? ' mine' : '') + '"><i class="fas fa-hourglass-half"></i> <span>Waiting on</span> ' + html + '</span>';
    };
    var style = document.createElement('style');
    style.textContent =
        '.bg-wo{display:inline-flex;flex-wrap:wrap;align-items:baseline;gap:4px;font-size:12px;line-height:1.5;color:#92400e;background:#fffbeb;border:1px solid #fde68a;border-radius:999px;padding:2px 10px;max-width:100%}' +
        '.bg-wo i{font-size:11px}.bg-wo small{color:#a16207;font-size:11px}.bg-wo b{font-weight:700}' +
        '.bg-wo.mine{color:#1e40af;background:#eff6ff;border-color:#bfdbfe}.bg-wo.mine small{color:#1d4ed8}' +
        '.bg-wo-also{color:#78716c}';
    document.head.appendChild(style);
})();
