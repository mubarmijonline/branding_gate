"""
The Finance team and what waits for Finance (Ahmed, 2026-12-01): everyone in
Finance, and above, sees the Finance Approvals page and finds it on the
Approvals menu; only who holds an approval decides. Whatever comes to Finance
for approval is told to the whole team: waiting on the desk, an announcement
for the rest. Rollback-based.
"""

import testdb  # noqa: F401  first: the test database, not the live one
import unittest

import MySQLdb
import MySQLdb.cursors

import branding_gate


class _RollbackConnection:
    def __init__(self, raw): self.raw = raw
    def commit(self): pass
    def rollback(self): pass
    def close(self): pass


class FinanceTeamTest(unittest.TestCase):

    def setUp(self):
        self.raw = MySQLdb.connect(host="localhost", user="ps", passwd="Aa@123456",
                                   db=testdb.DB, charset="utf8mb4", use_unicode=True)
        self.raw.autocommit(False)
        self.original = branding_gate.connection, branding_gate.notify_users
        self.addCleanup(self._undo)
        branding_gate.connection = lambda: (_RollbackConnection(self.raw), self.raw.cursor(MySQLdb.cursors.DictCursor))
        self.sent = []
        branding_gate.notify_users = lambda ids, title, content, **kw: self.sent.append((ids, title, kw)) or len(ids or [])
        branding_gate.app.config['TESTING'] = True
        self.cur = self.raw.cursor(MySQLdb.cursors.DictCursor)

    def _undo(self):
        branding_gate.connection, branding_gate.notify_users = self.original
        self.raw.rollback()
        self.raw.close()

    def one(self, role):
        self.cur.execute("""SELECT u.id FROM user u JOIN rbac_role r ON r.id = u.rbac_role_id
                            WHERE u.is_active = 1 AND r.code = %s ORDER BY u.id LIMIT 1""", (role,))
        row = self.cur.fetchone()
        if not row:
            self.skipTest('no active %s' % role)
        return row['id']

    def web(self, uid):
        perms, role = branding_gate.load_permissions(uid)
        web = branding_gate.app.test_client()
        with web.session_transaction() as s:
            s.update({'user_id': uid, 'mobile': 'm', 'email': 'e', 'username': 'u', 'name': 'T',
                      'roles': [role], 'perms': perms, 'role_code': role})
        return web

    def test_everyone_in_finance_sees_the_page_and_only_the_desk_decides(self):
        member, manager = self.web(self.one('finance_member')), self.web(self.one('finance_manager'))
        page = member.get('/finance/approvals')
        self.assertEqual(page.status_code, 200)
        self.assertIn('approval-shell fa-view-only', page.get_data(as_text=True))
        self.assertIn('data-wait="finance"', page.get_data(as_text=True))            # on the Approvals menu
        self.assertNotIn('approval-shell fa-view-only', manager.get('/finance/approvals').get_data(as_text=True))
        # What the page reads is open to the member; deciding is not.
        for url in ('/api/finance/pending-approvals', '/api/finance/expense-approvals?status=pending_finance',
                    '/api/finance/supplier-assignments', '/api/expense-tracking', '/api/finance/user-balances'):
            self.assertEqual(member.get(url).status_code, 200, url)
        self.assertEqual(member.post('/api/finance/transactions/1/approve', json={},
                                     headers={'Accept': 'application/json'}).status_code, 403)
        # Outside Finance: no page.
        outsider = self.web(self.one('operations_manager'))
        self.assertEqual(outsider.get('/finance/approvals', headers={'Accept': 'application/json'}).status_code, 403)

    def test_the_menu_number_is_what_waits_for_finance(self):
        manager = self.web(self.one('finance_manager'))
        before = manager.get('/api/approvals/waiting-counts').get_json()['counts']['finance']
        self.cur.execute("""INSERT INTO user_expense_tracking (user_id, tracking_code, amount, description, status, submitted_at, expense_date)
                            VALUES (%s, 'T-FIN', 10, 't', 'manager_approved', NOW(), CURDATE())""", (self.one('finance_member'),))
        self.assertEqual(manager.get('/api/approvals/waiting-counts').get_json()['counts']['finance'], before + 1)
        # The member decides nothing, so nothing waits on them.
        self.assertEqual(self.web(self.one('finance_member')).get('/api/approvals/waiting-counts').get_json()['counts']['finance'], 0)

    def test_the_whole_team_hears_and_it_waits_only_on_the_desk(self):
        manager, member = self.one('finance_manager'), self.one('finance_member')
        desk = branding_gate.finance_desk('finance_txn.approve')
        self.assertIn(manager, desk)
        self.assertNotIn(manager, desk.fyi)
        self.assertIn(member, desk)
        self.assertIn(member, desk.fyi)

    def test_a_sheet_its_manager_approved_is_told_to_finance(self):
        self.cur.execute("""SELECT u.id, u.name, u.manager_id FROM user u JOIN user m ON m.id = u.manager_id
                            WHERE u.is_active = 1 AND m.is_active = 1 AND m.manager_id IS NOT NULL ORDER BY u.id LIMIT 1""")
        staff = self.cur.fetchone()
        self.cur.execute("""INSERT INTO expense_tracking (tracking_code, user_id, user_name, total_amount, status, tracking_date)
                            VALUES ('ET-FIN-TEST', %s, %s, 120, 'pending', CURDATE())""", (staff['id'], staff['name']))
        sheet = self.cur.lastrowid
        r = self.web(staff['manager_id']).post('/api/expense-tracking/%d/manager-approve' % sheet, json={})
        self.assertEqual(r.status_code, 200, r.get_json())
        told = [(ids, title, kw) for ids, title, kw in self.sent if 'Expenses to approve' in title]
        self.assertEqual(len(told), 1, self.sent)
        ids, _, kw = told[0]
        self.assertIn(self.one('finance_manager'), ids)
        self.assertIn(self.one('finance_member'), ids)
        self.assertEqual(kw['link'], '/finance-expense-approval')
        self.assertEqual(kw['action']['stage'], 'finance')


if __name__ == '__main__':
    unittest.main()
