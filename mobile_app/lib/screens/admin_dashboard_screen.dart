import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../core/theme.dart';
import '../widgets/common_widgets.dart';
import 'checklist_builder_screen.dart';
import 'create_work_order_screen.dart';
import 'iot_device_dashboard_screen.dart';
import 'notifications_screen.dart';
import 'pdf_report_screen.dart';
import 'rework_management_screen.dart';
import 'role_selection_screen.dart';
import 'settings_screen.dart';
import 'user_profile_screen.dart';
import 'work_category_management_screen.dart';
import 'work_order_list_screen.dart';

class AdminDashboardScreen extends StatefulWidget {
  const AdminDashboardScreen({super.key});

  @override
  State<AdminDashboardScreen> createState() => _AdminDashboardScreenState();
}

class _AdminDashboardScreenState extends State<AdminDashboardScreen> {
  Map<String, dynamic>? _data;
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final res = await context.read<AuthProvider>().api.get('/admin/dashboard');
      setState(() => _data = Map<String, dynamic>.from(res));
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _loading = false);
    }
  }

  Future<void> _showCompanyEditorDialog() async {
    final auth = context.read<AuthProvider>();
    final c = auth.company ?? {};
    final nameCtrl = TextEditingController(text: c['name'] ?? '');
    final indCtrl = TextEditingController(text: c['industry_focus'] ?? '');
    final addrCtrl = TextEditingController(text: c['address'] ?? '');
    final emailCtrl = TextEditingController(text: c['contact_email'] ?? '');
    final phoneCtrl = TextEditingController(text: c['contact_phone'] ?? '');

    await showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Manage Company Information'),
        content: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextField(controller: nameCtrl, decoration: const InputDecoration(labelText: 'Company Name *')),
              const SizedBox(height: 8),
              TextField(controller: indCtrl, decoration: const InputDecoration(labelText: 'Industry Focus')),
              const SizedBox(height: 8),
              TextField(controller: addrCtrl, decoration: const InputDecoration(labelText: 'Address')),
              const SizedBox(height: 8),
              TextField(controller: emailCtrl, decoration: const InputDecoration(labelText: 'Contact Email')),
              const SizedBox(height: 8),
              TextField(controller: phoneCtrl, decoration: const InputDecoration(labelText: 'Contact Phone')),
            ],
          ),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel')),
          FilledButton(
            onPressed: () async {
              try {
                await auth.api.put('/admin/company', body: {
                  'name': nameCtrl.text.trim(),
                  'industry_focus': indCtrl.text.trim(),
                  'address': addrCtrl.text.trim(),
                  'contact_email': emailCtrl.text.trim(),
                  'contact_phone': phoneCtrl.text.trim(),
                });
                await auth.refreshSessionData();
                if (!mounted) return;
                Navigator.pop(ctx);
                ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Company info updated')));
              } catch (e) {
                if (!mounted) return;
                ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error: $e')));
              }
            },
            child: const Text('Save'),
          ),
        ],
      ),
    );
    nameCtrl.dispose();
    indCtrl.dispose();
    addrCtrl.dispose();
    emailCtrl.dispose();
    phoneCtrl.dispose();
  }

  Future<void> _showUsersManagerSheet() async {
    final api = context.read<AuthProvider>().api;
    List<Map<String, dynamic>> users = [];
    List<Map<String, dynamic>> depts = [];
    try {
      final uRes = await api.get('/admin/users');
      final dRes = await api.get('/admin/departments');
      users = List<Map<String, dynamic>>.from(uRes.map((e) => Map<String, dynamic>.from(e)));
      depts = List<Map<String, dynamic>>.from(dRes.map((e) => Map<String, dynamic>.from(e)));
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error loading users: $e')));
      return;
    }
    if (!mounted) return;
    await showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) => DraggableScrollableSheet(
          expand: false,
          initialChildSize: 0.78,
          builder: (_, scrollCtrl) => Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Text('Company Users & Access', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
                    FilledButton.icon(
                      onPressed: () async {
                        await _showAddUserDialog(depts);
                        final uRes = await api.get('/admin/users');
                        setS(() => users = List<Map<String, dynamic>>.from(uRes.map((e) => Map<String, dynamic>.from(e))));
                      },
                      icon: const Icon(Icons.person_add),
                      label: const Text('Add'),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                Expanded(
                  child: ListView.builder(
                    controller: scrollCtrl,
                    itemCount: users.length,
                    itemBuilder: (_, i) {
                      final u = users[i];
                      final active = u['is_active'] == true;
                      return Card(
                        child: ListTile(
                          title: Text(u['full_name'] ?? '', style: const TextStyle(fontWeight: FontWeight.w700)),
                          subtitle: Text('${u['email']} • ${(u['role'] ?? '').toString().toUpperCase()}'),
                          trailing: Switch(
                            value: active,
                            onChanged: (val) async {
                              await api.put('/admin/users/${u['id']}', body: {'is_active': val});
                              setS(() => u['is_active'] = val);
                            },
                          ),
                        ),
                      );
                    },
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Future<void> _showAddUserDialog([List<Map<String, dynamic>>? depts]) async {
    final api = context.read<AuthProvider>().api;
    final deptList = depts ?? List<Map<String, dynamic>>.from((await api.get('/admin/departments')).map((e) => Map<String, dynamic>.from(e)));
    if (!mounted) return;
    final nameCtrl = TextEditingController();
    final emailCtrl = TextEditingController();
    final passCtrl = TextEditingController();
    String role = 'technician';
    int? deptId;

    await showDialog(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) => AlertDialog(
          title: const Text('Add Company User'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                TextField(controller: nameCtrl, decoration: const InputDecoration(labelText: 'Full Name *')),
                const SizedBox(height: 10),
                TextField(controller: emailCtrl, decoration: const InputDecoration(labelText: 'Email *')),
                const SizedBox(height: 10),
                TextField(controller: passCtrl, obscureText: true, decoration: const InputDecoration(labelText: 'Password *')),
                const SizedBox(height: 10),
                DropdownButtonFormField<String>(
                  value: role,
                  decoration: const InputDecoration(labelText: 'Role'),
                  items: const [
                    DropdownMenuItem(value: 'technician', child: Text('Technician')),
                    DropdownMenuItem(value: 'supervisor', child: Text('Supervisor')),
                    DropdownMenuItem(value: 'admin', child: Text('Admin')),
                  ],
                  onChanged: (v) => setS(() => role = v ?? 'technician'),
                ),
                const SizedBox(height: 10),
                DropdownButtonFormField<int?>(
                  value: deptList.any((d) => d['id'] == deptId) ? deptId : null,
                  decoration: const InputDecoration(labelText: 'Department'),
                  items: [
                    const DropdownMenuItem<int?>(value: null, child: Text('Unassigned')),
                    ...deptList.map((d) => DropdownMenuItem<int?>(value: d['id'], child: Text(d['name']))),
                  ],
                  onChanged: (v) => setS(() => deptId = v),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel')),
            FilledButton(
              onPressed: () async {
                try {
                  await api.post('/admin/users', body: {
                    'full_name': nameCtrl.text.trim(),
                    'email': emailCtrl.text.trim(),
                    'password': passCtrl.text,
                    'role': role,
                    'department_id': deptId,
                  });
                  if (!mounted) return;
                  Navigator.pop(ctx);
                  ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('User added successfully')));
                } catch (e) {
                  if (!mounted) return;
                  ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error: $e')));
                }
              },
              child: const Text('Create User'),
            ),
          ],
        ),
      ),
    );
    nameCtrl.dispose();
    emailCtrl.dispose();
    passCtrl.dispose();
  }

  Future<void> _showDepartmentsAndIndustriesSheet() async {
    final api = context.read<AuthProvider>().api;
    List<Map<String, dynamic>> depts = [];
    List<Map<String, dynamic>> inds = [];
    try {
      final dRes = await api.get('/admin/departments');
      final iRes = await api.get('/admin/industries');
      depts = List<Map<String, dynamic>>.from(dRes.map((e) => Map<String, dynamic>.from(e)));
      inds = List<Map<String, dynamic>>.from(iRes.map((e) => Map<String, dynamic>.from(e)));
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error: $e')));
      return;
    }
    if (!mounted) return;
    final deptNameCtrl = TextEditingController();
    final indNameCtrl = TextEditingController();
    await showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) => DraggableScrollableSheet(
          expand: false,
          initialChildSize: 0.78,
          builder: (_, scrollCtrl) => ListView(
            controller: scrollCtrl,
            padding: const EdgeInsets.all(16),
            children: [
              const Text('Departments', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
              const SizedBox(height: 8),
              Row(
                children: [
                  Expanded(child: TextField(controller: deptNameCtrl, decoration: const InputDecoration(labelText: 'New Department Name'))),
                  const SizedBox(width: 8),
                  FilledButton(
                    onPressed: () async {
                      if (deptNameCtrl.text.trim().isEmpty) return;
                      await api.post('/admin/departments', body: {'name': deptNameCtrl.text.trim()});
                      deptNameCtrl.clear();
                      final dRes = await api.get('/admin/departments');
                      setS(() => depts = List<Map<String, dynamic>>.from(dRes.map((e) => Map<String, dynamic>.from(e))));
                      _load();
                    },
                    child: const Text('Add'),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Wrap(spacing: 6, runSpacing: 6, children: depts.map((d) => Chip(label: Text(d['name']))).toList()),
              const Divider(height: 28),
              const Text('Configured Industries', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
              const SizedBox(height: 8),
              Row(
                children: [
                  Expanded(child: TextField(controller: indNameCtrl, decoration: const InputDecoration(labelText: 'Add Custom Industry'))),
                  const SizedBox(width: 8),
                  FilledButton(
                    onPressed: () async {
                      if (indNameCtrl.text.trim().isEmpty) return;
                      await api.post('/admin/industries', body: {'name': indNameCtrl.text.trim()});
                      indNameCtrl.clear();
                      final iRes = await api.get('/admin/industries');
                      setS(() => inds = List<Map<String, dynamic>>.from(iRes.map((e) => Map<String, dynamic>.from(e))));
                    },
                    child: const Text('Add'),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Wrap(spacing: 6, runSpacing: 6, children: inds.map((i) => Chip(label: Text(i['name']))).toList()),
            ],
          ),
        ),
      ),
    );
    deptNameCtrl.dispose();
    indNameCtrl.dispose();
  }

  Future<void> _showAssetsManagerSheet() async {
    final api = context.read<AuthProvider>().api;
    List<Map<String, dynamic>> assets = [];
    try {
      final aRes = await api.get('/assets');
      assets = List<Map<String, dynamic>>.from(aRes.map((e) => Map<String, dynamic>.from(e)));
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error: $e')));
      return;
    }
    if (!mounted) return;
    final codeCtrl = TextEditingController();
    final nameCtrl = TextEditingController();
    final locCtrl = TextEditingController();
    await showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) => DraggableScrollableSheet(
          expand: false,
          initialChildSize: 0.78,
          builder: (_, scrollCtrl) => ListView(
            controller: scrollCtrl,
            padding: const EdgeInsets.all(16),
            children: [
              const Text('Assets & Equipment Registry', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
              const SizedBox(height: 10),
              TextField(controller: codeCtrl, decoration: const InputDecoration(labelText: 'Asset ID / Code *')),
              const SizedBox(height: 8),
              TextField(controller: nameCtrl, decoration: const InputDecoration(labelText: 'Asset / Equipment Name *')),
              const SizedBox(height: 8),
              TextField(controller: locCtrl, decoration: const InputDecoration(labelText: 'Site / Location')),
              const SizedBox(height: 8),
              FilledButton.icon(
                onPressed: () async {
                  if (codeCtrl.text.trim().isEmpty || nameCtrl.text.trim().isEmpty) return;
                  await api.post('/assets', body: {
                    'asset_code': codeCtrl.text.trim(),
                    'name': nameCtrl.text.trim(),
                    'location': locCtrl.text.trim(),
                  });
                  codeCtrl.clear();
                  nameCtrl.clear();
                  locCtrl.clear();
                  final aRes = await api.get('/assets');
                  setS(() => assets = List<Map<String, dynamic>>.from(aRes.map((e) => Map<String, dynamic>.from(e))));
                },
                icon: const Icon(Icons.add),
                label: const Text('Register Asset'),
              ),
              const Divider(height: 24),
              ...assets.map((a) => Card(
                    child: ListTile(
                      leading: const Icon(Icons.precision_manufacturing_outlined, color: ProofOpsTheme.navy),
                      title: Text('${a['asset_code']} • ${a['name']}', style: const TextStyle(fontWeight: FontWeight.w700)),
                      subtitle: Text(a['location'] ?? 'No location specified'),
                    ),
                  )),
            ],
          ),
        ),
      ),
    );
    codeCtrl.dispose();
    nameCtrl.dispose();
    locCtrl.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final auth = context.watch<AuthProvider>();
    final companyName = auth.company?['name'] ?? 'Admin Dashboard';

    return Scaffold(
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('Admin Enterprise Dashboard', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
            Text(companyName, style: const TextStyle(fontSize: 12, color: ProofOpsTheme.tealLight)),
          ],
        ),
        actions: [
          IconButton(
            icon: const Icon(Icons.notifications_outlined),
            onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const NotificationsScreen())),
          ),
          IconButton(
            icon: const Icon(Icons.person_outline),
            onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const UserProfileScreen())),
          ),
        ],
      ),
      drawer: Drawer(
        child: ListView(
          padding: EdgeInsets.zero,
          children: [
            DrawerHeader(
              decoration: const BoxDecoration(color: ProofOpsTheme.navy),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisAlignment: MainAxisAlignment.end,
                children: [
                  const Text('ProofOps AI', style: TextStyle(color: Colors.white, fontSize: 22, fontWeight: FontWeight.w800)),
                  Text(auth.user?['email'] ?? '', style: const TextStyle(color: ProofOpsTheme.tealLight, fontSize: 12)),
                ],
              ),
            ),
            ListTile(
              leading: const Icon(Icons.work_outline),
              title: const Text('All Work Orders'),
              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const WorkOrderListScreen())),
            ),
            ListTile(
              leading: const Icon(Icons.add_task),
              title: const Text('Create Work Order'),
              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const CreateWorkOrderScreen())),
            ),
            ListTile(
              leading: const Icon(Icons.category_outlined),
              title: const Text('Work Categories & Standards'),
              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const WorkCategoryManagementScreen())),
            ),
            ListTile(
              leading: const Icon(Icons.checklist_outlined),
              title: const Text('Checklist Builder'),
              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const ChecklistBuilderScreen())),
            ),
            ListTile(
              leading: const Icon(Icons.sensors_outlined),
              title: const Text('IoT Device Dashboard'),
              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const IoTDeviceDashboardScreen())),
            ),
            ListTile(
              leading: const Icon(Icons.replay_circle_filled_outlined),
              title: const Text('Rework Management'),
              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const ReworkManagementScreen())),
            ),
            ListTile(
              leading: const Icon(Icons.picture_as_pdf_outlined),
              title: const Text('PDF Reports'),
              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const PdfReportScreen())),
            ),
            const Divider(),
            ListTile(
              leading: const Icon(Icons.business_outlined),
              title: const Text('Company Profile'),
              onTap: () {
                Navigator.pop(context);
                _showCompanyEditorDialog();
              },
            ),
            ListTile(
              leading: const Icon(Icons.people_outline),
              title: const Text('Manage Users & Roles'),
              onTap: () {
                Navigator.pop(context);
                _showUsersManagerSheet();
              },
            ),
            ListTile(
              leading: const Icon(Icons.apartment_outlined),
              title: const Text('Departments & Industries'),
              onTap: () {
                Navigator.pop(context);
                _showDepartmentsAndIndustriesSheet();
              },
            ),
            ListTile(
              leading: const Icon(Icons.precision_manufacturing_outlined),
              title: const Text('Assets & Equipment'),
              onTap: () {
                Navigator.pop(context);
                _showAssetsManagerSheet();
              },
            ),
            ListTile(
              leading: const Icon(Icons.swap_horiz),
              title: const Text('Switch Workspace View'),
              onTap: () => Navigator.pushReplacement(context, MaterialPageRoute(builder: (_) => const RoleSelectionScreen())),
            ),
            ListTile(
              leading: const Icon(Icons.settings_outlined),
              title: const Text('Settings'),
              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const SettingsScreen())),
            ),
          ],
        ),
      ),
      body: RefreshIndicator(
        onRefresh: _load,
        child: _loading
            ? const Center(child: CircularProgressIndicator())
            : _error != null
                ? ListView(padding: const EdgeInsets.all(16), children: [ErrorBanner(message: _error!, onRetry: _load)])
                : _buildDashboardBody(),
      ),
      floatingActionButton: FloatingActionButton.extended(
        backgroundColor: ProofOpsTheme.teal,
        foregroundColor: Colors.white,
        icon: const Icon(Icons.add),
        label: const Text('New Work Order'),
        onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const CreateWorkOrderScreen())).then((_) => _load()),
      ),
    );
  }

  Widget _buildDashboardBody() {
    final kpis = Map<String, dynamic>.from(_data?['kpis'] ?? {});
    final charts = Map<String, dynamic>.from(_data?['charts'] ?? {});
    final avgScore = kpis['average_quality_score'];

    final kpiItems = [
      ('Total Work Orders', '${kpis['total_work_orders'] ?? 0}', Icons.assignment, ProofOpsTheme.navy),
      ('Assigned Work', '${kpis['assigned_work'] ?? 0}', Icons.assignment_ind, const Color(0xFF2563EB)),
      ('In Progress', '${kpis['in_progress'] ?? 0}', Icons.engineering, ProofOpsTheme.teal),
      ('Pending AI Check', '${kpis['pending_ai_verification'] ?? 0}', Icons.psychology, Colors.indigo),
      ('Pending Review', '${kpis['pending_supervisor_review'] ?? 0}', Icons.rate_review, ProofOpsTheme.warning),
      ('Approved Work', '${kpis['approved_work'] ?? 0}', Icons.check_circle, ProofOpsTheme.success),
      ('Rejected Work', '${kpis['rejected_work'] ?? 0}', Icons.cancel, ProofOpsTheme.danger),
      ('Rework Required', '${kpis['rework_required'] ?? 0}', Icons.refresh, Colors.deepOrange),
      ('Active IoT Devices', '${kpis['active_iot_devices'] ?? 0}', Icons.sensors, ProofOpsTheme.success),
      ('Offline IoT Devices', '${kpis['offline_iot_devices'] ?? 0}', Icons.sensors_off, ProofOpsTheme.textMuted),
      ('Avg Quality Score', avgScore != null ? '$avgScore%' : 'N/A', Icons.star_half, ProofOpsTheme.teal),
    ];

    final dist = Map<String, dynamic>.from(charts['quality_score_distribution'] ?? {});
    final catPerf = List<Map<String, dynamic>>.from((charts['work_category_performance'] ?? []).map((e) => Map<String, dynamic>.from(e)));
    final deptPerf = List<Map<String, dynamic>>.from((charts['department_performance'] ?? []).map((e) => Map<String, dynamic>.from(e)));
    final monthlyTrend = List<Map<String, dynamic>>.from((charts['monthly_verification_trends'] ?? []).map((e) => Map<String, dynamic>.from(e)));
    final reworkTrend = List<Map<String, dynamic>>.from((charts['rework_trends'] ?? []).map((e) => Map<String, dynamic>.from(e)));
    final workComp = Map<String, dynamic>.from(charts['work_completion'] ?? {});

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            ActionChip(
              avatar: const Icon(Icons.category, size: 18),
              label: const Text('Categories'),
              onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const WorkCategoryManagementScreen())),
            ),
            ActionChip(
              avatar: const Icon(Icons.checklist, size: 18),
              label: const Text('Checklists'),
              onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const ChecklistBuilderScreen())),
            ),
            ActionChip(
              avatar: const Icon(Icons.sensors, size: 18),
              label: const Text('IoT Devices'),
              onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const IoTDeviceDashboardScreen())),
            ),
            ActionChip(
              avatar: const Icon(Icons.people, size: 18),
              label: const Text('Users'),
              onPressed: _showUsersManagerSheet,
            ),
            ActionChip(
              avatar: const Icon(Icons.apartment, size: 18),
              label: const Text('Industries & Depts'),
              onPressed: _showDepartmentsAndIndustriesSheet,
            ),
            ActionChip(
              avatar: const Icon(Icons.list_alt, size: 18),
              label: const Text('Work Orders'),
              onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const WorkOrderListScreen())),
            ),
          ],
        ),
        const SizedBox(height: 14),
        GridView.builder(
          shrinkWrap: true,
          physics: const NeverScrollableScrollPhysics(),
          gridDelegate: const SliverGridDelegateWithMaxCrossAxisExtent(
            maxCrossAxisExtent: 200,
            childAspectRatio: 1.4,
            crossAxisSpacing: 10,
            mainAxisSpacing: 10,
          ),
          itemCount: kpiItems.length,
          itemBuilder: (_, i) => StatKpiCard(
            title: kpiItems[i].$1,
            value: kpiItems[i].$2,
            icon: kpiItems[i].$3,
            color: kpiItems[i].$4,
          ),
        ),
        const SizedBox(height: 18),
        _ChartCard(
          title: 'Work Completion Status Breakdown',
          child: _buildBarChartFromMap(workComp, ProofOpsTheme.navy),
        ),
        _ChartCard(
          title: 'Quality Score Distribution',
          child: _buildScorePieChart(dist),
        ),
        _ChartCard(
          title: 'Department Performance',
          child: _buildPerformanceList(deptPerf, 'department'),
        ),
        _ChartCard(
          title: 'Work Category Performance',
          child: _buildPerformanceList(catPerf, 'category'),
        ),
        _ChartCard(
          title: 'Monthly Verification Trends',
          child: _buildTrendLineChart(monthlyTrend, ProofOpsTheme.teal),
        ),
        _ChartCard(
          title: 'Rework Trends',
          child: _buildTrendLineChart(reworkTrend, ProofOpsTheme.warning),
        ),
        const SizedBox(height: 70),
      ],
    );
  }

  Widget _buildBarChartFromMap(Map<String, dynamic> map, Color barColor) {
    if (map.isEmpty) return const Text('No work orders recorded yet.', style: TextStyle(color: ProofOpsTheme.textMuted));
    final entries = map.entries.toList();
    return SizedBox(
      height: 180,
      child: BarChart(
        BarChartData(
          borderData: FlBorderData(show: false),
          titlesData: FlTitlesData(
            topTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
            rightTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
            bottomTitles: AxisTitles(
              sideTitles: SideTitles(
                showTitles: true,
                getTitlesWidget: (val, _) {
                  final idx = val.toInt();
                  if (idx < 0 || idx >= entries.length) return const SizedBox.shrink();
                  return Padding(
                    padding: const EdgeInsets.only(top: 6),
                    child: Text(entries[idx].key.substring(0, entries[idx].key.length.clamp(0, 6)), style: const TextStyle(fontSize: 10)),
                  );
                },
              ),
            ),
          ),
          barGroups: List.generate(
            entries.length,
            (i) => BarChartGroupData(
              x: i,
              barRods: [BarChartRodData(toY: (entries[i].value as num).toDouble(), color: barColor, width: 16, borderRadius: BorderRadius.circular(4))],
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildScorePieChart(Map<String, dynamic> dist) {
    final total = dist.values.fold<num>(0, (a, b) => a + (b as num));
    if (total == 0) return const Text('No scored work orders yet.', style: TextStyle(color: ProofOpsTheme.textMuted));
    final buckets = [
      ('90-100', (dist['90_100'] ?? 0) as num, ProofOpsTheme.success),
      ('75-89', (dist['75_89'] ?? 0) as num, ProofOpsTheme.teal),
      ('50-74', (dist['50_74'] ?? 0) as num, ProofOpsTheme.warning),
      ('<50', (dist['below_50'] ?? 0) as num, ProofOpsTheme.danger),
    ];
    final sections = buckets
        .where((b) => b.$2 > 0)
        .map((b) => PieChartSectionData(value: b.$2.toDouble(), title: '${b.$1}\n(${b.$2})', color: b.$3, radius: 52, titleStyle: const TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w700)))
        .toList();
    return SizedBox(height: 170, child: PieChart(PieChartData(sections: sections, centerSpaceRadius: 28)));
  }

  Widget _buildPerformanceList(List<Map<String, dynamic>> rows, String labelKey) {
    if (rows.isEmpty) return const Text('No data yet.', style: TextStyle(color: ProofOpsTheme.textMuted));
    return Column(
      children: rows.map((r) {
        final avg = r['avg_quality_score'];
        return ListTile(
          dense: true,
          contentPadding: EdgeInsets.zero,
          title: Text(r[labelKey]?.toString() ?? 'N/A', style: const TextStyle(fontWeight: FontWeight.w600)),
          subtitle: Text('Total Work Orders: ${r['total_work_orders']}'),
          trailing: Chip(label: Text(avg != null ? '$avg%' : 'N/A')),
        );
      }).toList(),
    );
  }

  Widget _buildTrendLineChart(List<Map<String, dynamic>> points, Color color) {
    if (points.isEmpty) return const Text('No trend history yet.', style: TextStyle(color: ProofOpsTheme.textMuted));
    return SizedBox(
      height: 165,
      child: LineChart(
        LineChartData(
          minY: 0,
          borderData: FlBorderData(show: false),
          titlesData: FlTitlesData(
            topTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
            rightTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
            bottomTitles: AxisTitles(
              sideTitles: SideTitles(
                showTitles: true,
                interval: 1,
                getTitlesWidget: (val, _) {
                  final idx = val.toInt();
                  if (idx < 0 || idx >= points.length || val != idx.toDouble()) return const SizedBox.shrink();
                  return Padding(
                    padding: const EdgeInsets.only(top: 6),
                    child: Text(points[idx]['month']?.toString() ?? '', style: const TextStyle(fontSize: 10)),
                  );
                },
              ),
            ),
          ),
          lineBarsData: [
            LineChartBarData(
              isCurved: points.length > 1,
              color: color,
              barWidth: 3,
              dotData: const FlDotData(show: true),
              spots: List.generate(points.length, (i) => FlSpot(i.toDouble(), (points[i]['count'] as num).toDouble())),
            ),
          ],
        ),
      ),
    );
  }
}

class _ChartCard extends StatelessWidget {
  final String title;
  final Widget child;
  const _ChartCard({required this.title, required this.child});

  @override
  Widget build(BuildContext context) {
    return Card(
      margin: const EdgeInsets.only(bottom: 14),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(title, style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700, color: ProofOpsTheme.navy)),
            const SizedBox(height: 12),
            child,
          ],
        ),
      ),
    );
  }
}
