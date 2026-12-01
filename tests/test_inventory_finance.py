"""
Regular stock moves through Finance and sits on 1105 (Ahmed, 2026-12-01).

A movement on a regular (not credit) item is asked for and waits: stock does
not move until Finance approves, and then it is on the books at cost. Stock
bought is owed to its supplier like any purchase. Rollback-based.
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


class InventoryThroughFinanceTest(unittest.TestCase):

    def setUp(self):
        self.raw = MySQLdb.connect(host="localhost", user="ps", passwd="Aa@123456",
                                   db=testdb.DB, charset="utf8mb4", use_unicode=True)
        self.raw.autocommit(False)
        self.original = branding_gate.connection, branding_gate.notify_users, branding_gate.notify_user
        self.addCleanup(self._undo)
        branding_gate.connection = lambda: (_RollbackConnection(self.raw), self.raw.cursor(MySQLdb.cursors.DictCursor))
        self.sent = []
        branding_gate.notify_users = lambda ids, title, content, **kw: self.sent.append((list(ids or []), title, kw)) or 1
        branding_gate.notify_user = lambda uid, title, content, **kw: self.sent.append(([uid], title, kw)) or 1
        branding_gate.app.config['TESTING'] = True
        self.cur = self.raw.cursor(MySQLdb.cursors.DictCursor)
        self.cur.execute("INSERT INTO entities (entity_name, entity_code, status, created_by) VALUES ('Fin Stock', 'FIN-STOCK', 'active', 'tests')")
        self.entity = self.cur.lastrowid
        self.cur.execute("SELECT id FROM supplier WHERE account_code IS NOT NULL ORDER BY id LIMIT 1")
        self.supplier = self.cur.fetchone()['id']
        self.warehouse, self.finance = self.web('operations_member'), self.web('finance_manager')
        self.admin = self.web('admin')   # holds the Finance approval and the warehouse's rights
        self.item = self.add_item('Finance Stock Probe')

    def _undo(self):
        branding_gate.connection, branding_gate.notify_users, branding_gate.notify_user = self.original
        self.raw.rollback()
        self.raw.close()

    def one(self, role):
        self.cur.execute("""SELECT u.id FROM user u JOIN rbac_role r ON r.id = u.rbac_role_id
                            WHERE u.is_active = 1 AND r.code = %s ORDER BY u.id LIMIT 1""", (role,))
        row = self.cur.fetchone()
        if not row:
            self.skipTest('no active %s' % role)
        return row['id']

    def web(self, role):
        uid = self.one(role)
        perms, code = branding_gate.load_permissions(uid)
        web = branding_gate.app.test_client()
        with web.session_transaction() as s:
            s.update({'user_id': uid, 'mobile': 'm', 'email': 'e', 'username': 'u%d' % uid, 'name': 'T %s' % role,
                      'roles': [code], 'perms': perms, 'role_code': code})
        return web

    def add_item(self, name, by=None, **more):
        body = (by or self.admin).post('/api/inventory/items/add', json=dict(
            {'item_name': name, 'entity_id': self.entity, 'minimum_stock_level': 0}, **more)).get_json()
        self.assertTrue(body['success'], body)
        return body['item_id']

    def stock(self, item=None):
        self.cur.execute("SELECT quantity_in_stock, average_cost FROM inventory_items WHERE id = %s", (item or self.item,))
        row = self.cur.fetchone()
        return float(row['quantity_in_stock']), float(row['average_cost'] or 0)

    def move(self, web=None, **movement):
        return (web or self.warehouse).post('/api/inventory/transactions/add', json=dict({'item_id': self.item}, **movement))

    def decide(self, request_id, decision='approve', web=None, **body):
        return (web or self.finance).post('/api/finance/inventory-movements/%d/%s' % (request_id, decision), json=body)

    def account(self, code):
        tree = self.finance.get('/api/finance/tree').get_json()
        self.assertTrue(tree['balanced'], (tree['debit'], tree['credit']))
        node = branding_gate.chart_find(tree['classes'], code)
        return node['debit'], node['credit']

    def test_stock_bought_waits_then_moves_and_is_owed_to_the_supplier(self):
        stock_d, _ = self.account('1105')
        owed = branding_gate.supplier_statement(self.cur, self.supplier)['closing']
        r = self.move(transaction_type='purchase', quantity=10, unit_cost=50, supplier_id=self.supplier)
        body = r.get_json()
        self.assertEqual(r.status_code, 200, body)
        self.assertTrue(body['pending'])
        self.assertEqual(self.stock()[0], 0.0)                                   # nothing moved
        self.assertEqual(self.account('1105')[0], stock_d)                       # nothing booked
        # The whole Finance team is told; it waits on the desk.
        told = [s for s in self.sent if 'Stock movement to approve' in s[1]]
        self.assertEqual(len(told), 1)
        self.assertIn(self.one('finance_manager'), told[0][0])
        self.assertIn(self.one('finance_member'), told[0][0])
        listed = self.finance.get('/api/finance/inventory-movements').get_json()
        mine = next(x for x in listed['requests'] if x['id'] == body['request_id'])
        self.assertEqual((mine['total'], mine['debit'], mine['credit']), (500.0, '1105', '2101'))
        self.assertTrue(listed['can_decide'])
        self.assertTrue(mine['waiting_on']['people'])
        # The warehouse sees it waiting, and Finance's member reads but does not decide.
        waiting = self.warehouse.get('/api/inventory/movement-requests?item_id=%d' % self.item).get_json()['requests']
        self.assertEqual([w['status'] for w in waiting], ['pending'])
        member = self.web('finance_member')
        self.assertFalse(member.get('/api/finance/inventory-movements').get_json()['can_decide'])
        self.assertEqual(self.decide(body['request_id'], web=member).status_code, 403)
        self.assertEqual(self.decide(body['request_id'], web=self.warehouse).status_code, 403)

        self.assertEqual(self.decide(body['request_id']).status_code, 200)
        self.assertEqual(self.stock(), (10.0, 50.0))
        self.assertAlmostEqual(self.account('1105')[0] - stock_d, 500)
        statement = branding_gate.supplier_statement(self.cur, self.supplier)
        self.assertAlmostEqual(statement['closing'] - owed, 500)                 # owed, to be paid like any purchase
        self.assertIn('Stock received', [e['label'] for e in statement['entries']])
        self.assertEqual(self.decide(body['request_id']).status_code, 400)       # once
        self.assertTrue([s for s in self.sent if 'Stock movement approved' in s[1]])

    def test_stock_bought_names_its_supplier(self):
        r = self.move(transaction_type='purchase', quantity=5, unit_cost=10)
        self.assertEqual(r.status_code, 400)
        self.assertIn('supplier', r.get_json()['error'])
        # Calling it opening stock from the form does not get round it.
        self.assertEqual(self.move(transaction_type='purchase', quantity=5, unit_cost=10,
                                   reference_type='initial_stock').status_code, 400)

    def test_what_leaves_is_cost_of_goods_at_the_average_and_cannot_overdraw(self):
        self.move(web=self.admin, transaction_type='purchase', quantity=10, unit_cost=50, supplier_id=self.supplier)
        self.assertEqual(self.stock()[0], 10.0)                                  # entered by who approves: no second desk
        stock_c, cogs_d = self.account('1105')[1], self.account('5101')[0]
        first = self.move(transaction_type='stock_out', quantity=6, unit_cost=0).get_json()
        second = self.move(transaction_type='stock_out', quantity=6, unit_cost=0).get_json()
        self.assertTrue(first['pending'] and second['pending'])
        self.assertEqual(self.stock()[0], 10.0)
        self.assertEqual(self.decide(first['request_id']).status_code, 200)
        self.assertEqual(self.stock()[0], 4.0)
        self.assertAlmostEqual(self.account('1105')[1] - stock_c, 300)           # 6 at the average of 50
        self.assertAlmostEqual(self.account('5101')[0] - cogs_d, 300)
        # The second no longer fits: refused, still waiting, nothing moved.
        r = self.decide(second['request_id'])
        self.assertEqual(r.status_code, 400)
        self.assertIn('Insufficient stock', r.get_json()['error'])
        self.assertEqual(self.stock()[0], 4.0)
        # More than the shelf holds is not even asked for.
        self.assertEqual(self.move(transaction_type='stock_out', quantity=99).status_code, 400)

    def test_declined_or_withdrawn_nothing_moves(self):
        self.sent.clear()
        a = self.move(transaction_type='purchase', quantity=3, unit_cost=7, supplier_id=self.supplier).get_json()
        self.assertEqual(self.decide(a['request_id'], 'reject').status_code, 400)           # a reason is required
        self.assertEqual(self.decide(a['request_id'], 'reject', reason='No invoice').status_code, 200)
        self.assertTrue([s for s in self.sent if 'Stock movement declined' in s[1]])
        b = self.move(transaction_type='purchase', quantity=3, unit_cost=7, supplier_id=self.supplier).get_json()
        other = self.web('operations_manager')
        self.assertEqual(other.post('/api/inventory/movement-requests/%d/cancel' % b['request_id']).status_code, 400)
        self.assertEqual(self.warehouse.post('/api/inventory/movement-requests/%d/cancel' % b['request_id']).status_code, 200)
        self.assertEqual(self.decide(b['request_id']).status_code, 400)                     # nothing left to approve
        self.assertEqual(self.stock()[0], 0.0)
        shown = self.warehouse.get('/api/inventory/movement-requests?item_id=%d' % self.item).get_json()['requests']
        self.assertEqual([(w['status'], w['decision_note']) for w in shown], [('rejected', 'No invoice')])

    def test_an_items_opening_stock_waits_too_and_is_stock_we_already_had(self):
        retained = self.account('3103')[1]
        body = self.warehouse.post('/api/inventory/items/add', json={
            'item_name': 'Opening Probe', 'entity_id': self.entity, 'minimum_stock_level': 0,
            'quantity_in_stock': 20, 'average_cost': 5}).get_json()
        self.assertTrue(body['success'] and body['stock_pending'], body)
        self.assertEqual(self.stock(body['item_id'])[0], 0.0)
        waiting = self.finance.get('/api/finance/inventory-movements').get_json()['requests']
        mine = next(x for x in waiting if x['item_id'] == body['item_id'])
        self.assertTrue(mine['opening'])
        self.assertEqual((mine['debit'], mine['credit']), ('1105', '3103'))
        self.assertEqual(self.decide(mine['id']).status_code, 200)
        self.assertEqual(self.stock(body['item_id']), (20.0, 5.0))
        self.assertAlmostEqual(self.account('3103')[1] - retained, 100)

    def test_a_credit_items_stock_is_not_ours_and_moves_at_once(self):
        credit = self.add_item('Credit Probe', by=self.warehouse, is_credit_item=True)
        before = self.account('1105')
        r = self.warehouse.post('/api/inventory/transactions/add', json={
            'item_id': credit, 'transaction_type': 'credit_in', 'quantity': 8, 'unit_cost': 30})
        self.assertEqual(r.status_code, 200, r.get_json())
        self.assertFalse(r.get_json().get('pending'))
        self.assertEqual(self.stock(credit)[0], 8.0)
        self.assertEqual(self.account('1105'), before)

    def test_it_counts_on_the_approvals_menu(self):
        counts = lambda: self.finance.get('/api/approvals/waiting-counts').get_json()['counts']['finance']
        before = counts()
        self.move(transaction_type='purchase', quantity=1, unit_cost=1, supplier_id=self.supplier)
        self.assertEqual(counts(), before + 1)


if __name__ == '__main__':
    unittest.main()
