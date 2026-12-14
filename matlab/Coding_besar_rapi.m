%% ========================================================================
%  HMH ANALYSIS STRUCTURE - versi MATLAB
%  ANALISIS STRUKTUR JACKET 3D AKIBAT BEBAN GELOMBANG + ARUS (MORISON)
%  Metode kekakuan langsung, elemen balok-ruang 12 DOF
%
%  Satuan : kN, m, kPa, s
%  Sumbu  : Y = arah rambat gelombang & arus, X = horizontal tegak lurus gelombang,
%           Z = ke atas (tangan kanan), z = 0 di MWL,
%           dasar laut di z = -kedalaman
%
%  joint.xlsx  : No | x | y | z | dx dy dz Mx My Mz (1=bebas, 0=jepit)
%                   | Fx Fy Fz Mx My Mz (beban titik, kN & kN.m, global)
%  member.xlsx : No | Joint 1 | Joint 2 | D luar (m) | Tebal (m) | E (kPa) | v
%
%  Catatan Morison:
%  Gaya Morison dihitung dalam bentuk vektor untuk SEMUA orientasi batang,
%  jadi tidak perlu lagi dibagi per kasus (horizontal/vertikal/miring):
%     v_n = v - (v.e)e   (komponen kecepatan tegak lurus batang)
%     a_n = a - (a.e)e   (komponen percepatan tegak lurus batang)
%     q   = rho*Cm*(pi*D^2/4)*a_n + 0.5*rho*Cd*D*|v_n|*v_n
%  e = vektor satuan sumbu batang. Vektor q (global) lalu ditransformasikan
%  ke sumbu lokal y dan z elemen, dan dijadikan beban trapesium.
%  ========================================================================
clear; clc;

%% 1. KONSTANTA & PENGATURAN
rho      = 1025;    % massa jenis air laut (kg/m^3)
g        = 9.81;    % percepatan gravitasi (m/s^2)
t_fase   = 0;       % waktu/fase gelombang yang ditinjau (s), 0 = puncak di y = 0
pakai_w  = false;   % true  = ikutkan kecepatan & percepatan VERTIKAL partikel air
                    % false = hanya komponen horizontal (asumsi kode lama)

%% 2. INPUT
joint  = readmatrix('joint.xlsx');      % baris judul otomatis dilewati
member = readmatrix('member.xlsx');
joint(isnan(joint))   = 0;              % sel kosong dianggap 0
member(isnan(member)) = 0;

nama_output = input('Masukkan Nama File Output              : ', 's');
T     = input('Masukkan Perioda Gelombang T (s)       : ');
H     = input('Masukkan Tinggi Gelombang H (m)        : ');

% info elevasi struktur sebagai acuan memilih kedalaman perairan
z_min = min(joint(:,4));   z_max = max(joint(:,4));
fprintf('\n  Info struktur (z = 0 di MWL):\n');
fprintf('    Titik terdalam  z = %8.2f m  (Joint %s)\n', z_min, regexprep(num2str(find(joint(:,4) == z_min).'), '\s+', ', '));
fprintf('    Titik tertinggi z = %8.2f m  (Joint %s)\n', z_max, regexprep(num2str(find(joint(:,4) == z_max).'), '\s+', ', '));
fprintf('    -> kedalaman perairan agar dasar struktur tepat di dasar laut: d = %.2f m\n\n', -z_min);

d     = input('Masukkan Kedalaman Perairan d (m)      : ');
if d < -z_min
    fprintf(['  Peringatan: d = %.2f m lebih dangkal dari titik terdalam (%.2f m).\n' ...
             '  Bagian struktur di bawah z = %.2f m tidak dikenai beban gelombang/arus.\n'], d, -z_min, -d);
elseif d > -z_min
    fprintf('  Catatan: dasar struktur berada %.2f m di atas dasar laut.\n', d + z_min);
end
if z_max > 0
    fprintf('  Catatan: bagian struktur di atas z = 0 (MWL) tidak terendam air.\n');
end
Cm    = input('Masukkan Koefisien Massa Cm            : ');
Cd    = input('Masukkan Koefisien Drag Cd             : ');
U0    = input('Masukkan Kecepatan Arus di Permukaan (m/s): ');
n_pw  = input('Masukkan Konstanta Power Law n (mis. 7) : ');

%% 3. PARAMETER GELOMBANG (teori linier / Airy)
k     = bilangan_gelombang(T, d, g);
gel   = struct('H',H, 'T',T, 'd',d, 'k',k, 'omega',2*pi/T, ...
               't',t_fase, 'pakai_w',pakai_w);
arus  = struct('U0',U0, 'n',n_pw, 'd',d);
fprintf('\nPanjang gelombang L = %.3f m, k = %.5f rad/m\n', 2*pi/k, k);

%% 4. PENOMORAN DERAJAT KEBEBASAN (DOF)
nJ    = size(joint, 1);
nM    = size(member, 1);
XYZ   = joint(:, 2:4);
bebas = joint(:, 5:10) ~= 0;          % nJ x 6, true = DOF bebas
nDOF  = nnz(bebas);

kodeT = zeros(6, nJ);
kodeT(bebas.') = 1:nDOF;              % dinomori joint demi joint
kode  = kodeT.';                      % kode(j,:) = nomor DOF joint j (0 = jepit)

beban_titik = joint(:, 11:16).';
F = beban_titik(bebas.');             % vektor beban titik pada DOF bebas

%% 5. TAMPILKAN DATA STRUKTUR & GAMBAR (sebelum input beban merata)
tampilkan_struktur(joint, member);
plot_struktur(XYZ, member);
file_gambar = ['gambar_struktur_' nama_output '.png'];
exportgraphics(figure(1), file_gambar, 'Resolution', 200);
fprintf('Gambar struktur disimpan di %s\n', file_gambar);

%% 6. BEBAN MERATA TAMBAHAN (opsional, arah lokal elemen)
q_tambahan = zeros(nM, 4);            % [qy1 qy2 qz1 qz2] kN/m, arah + sumbu lokal
teks = input(['\nNomor elemen yang menerima beban merata tambahan\n' ...
              '(contoh: 2  atau  1 3  atau  1:3, tekan Enter jika tidak ada): '], 's');
el_merata = str2num(teks); %#ok<ST2NM>  % menerima "1 3", "[1 3]", "1,3", "1:3"
el_merata = el_merata(el_merata >= 1 & el_merata <= nM & el_merata == round(el_merata));
for e = el_merata(:).'
    arah = upper(input(sprintf('  Elemen-%d, arah lokal (Y/Z): ', e), 's'));
    q1   = input(sprintf('  Elemen-%d, beban di ujung 1 (kN/m): ', e));
    q2   = input(sprintf('  Elemen-%d, beban di ujung 2 (kN/m): ', e));
    if strcmp(arah, 'Y')
        q_tambahan(e, 1:2) = [q1 q2];
    else
        q_tambahan(e, 3:4) = [q1 q2];
    end
end

%% 7. MATRIKS ELEMEN, BEBAN MORISON, DAN PERAKITAN
K   = zeros(nDOF);
F0  = zeros(nDOF, 1);
el  = struct('ids',{}, 'aktif',{}, 'T',{}, 'k',{}, 'f0',{}, 'L',{});
tabel_morison = zeros(2*nM, 10);      % untuk output

for e = 1:nM
    j1 = member(e, 2);   j2 = member(e, 3);
    P1 = XYZ(j1, :);     P2 = XYZ(j2, :);
    D  = member(e, 4);   tb = member(e, 5);
    E  = member(e, 6);   nu = member(e, 7);

    % --- properti penampang & matriks elemen
    [A, Iy, Jt, G] = properti_pipa(D, tb, E, nu);
    L        = norm(P2 - P1);
    [Te, R]  = matriks_transformasi(P1, P2);
    ke       = matriks_kekakuan(A, E, G, Jt, Iy, L);
    ex       = R(1, :);                         % vektor satuan sumbu batang

    % --- beban Morison di kedua ujung (global, kN/m) -> lokal
    qG = zeros(2, 3);
    titik = [P1; P2];
    for s = 1:2
        [qG(s,:), kin] = gaya_morison(titik(s,:), ex, D, Cm, Cd, rho, gel, arus);
        tabel_morison(2*(e-1)+s, :) = [e, s, titik(s,3), kin.u, kin.ax, kin.uc, qG(s,:), 0];
    end
    qL = (R * qG.').';                          % baris = ujung, kolom = [x y z] lokal
    tabel_morison(2*e-1:2*e, 10) = hypot(qL(:,2), qL(:,3));

    % --- gaya ujung jepit (fixed-end forces), arah lokal
    qy = qL(:,2).' + q_tambahan(e, 1:2);
    qz = qL(:,3).' + q_tambahan(e, 3:4);
    f0 = fef_trapesium(L, qy(1), qy(2), 'Y') + fef_trapesium(L, qz(1), qz(2), 'Z');

    % --- perakitan ke sistem global
    ids   = [kode(j1,:), kode(j2,:)];
    aktif = ids > 0;
    kg    = Te.' * ke * Te;
    f0g   = Te.' * f0;
    K(ids(aktif), ids(aktif)) = K(ids(aktif), ids(aktif)) + kg(aktif, aktif);
    F0(ids(aktif))            = F0(ids(aktif)) + f0g(aktif);

    el(e) = struct('ids',ids, 'aktif',aktif, 'T',Te, 'k',ke, 'f0',f0, 'L',L);
end

%% 8. PENYELESAIAN: K*d = F - F0
d_bebas = K \ (F - F0);

gaya_lokal  = zeros(nM, 12);
gaya_global = zeros(nM, 12);
for e = 1:nM
    dg = zeros(12, 1);
    dg(el(e).aktif) = d_bebas(el(e).ids(el(e).aktif));
    dl = el(e).T * dg;
    fl = el(e).k * dl + el(e).f0;               % gaya ujung elemen, lokal
    gaya_lokal(e, :)  = fl.';
    gaya_global(e, :) = (el(e).T.' * fl).';
end

% perpindahan semua joint (yang dijepit = 0)
perpindahan = zeros(nJ, 6);
perpindahan(kode > 0) = d_bebas(kode(kode > 0));

%% 9. OUTPUT KE EXCEL (tabel rapi: judul, satuan, header berwarna, border)
file_excel = [nama_output '.xlsx'];
if isfile(file_excel), delete(file_excel); end

% reaksi tumpuan = gaya dari tumpuan ke struktur
%                = jumlah gaya ujung elemen (global) di joint itu - beban titik
reaksi = zeros(nJ, 6);
for e = 1:nM
    reaksi(member(e,2), :) = reaksi(member(e,2), :) + gaya_global(e, 1:6);
    reaksi(member(e,3), :) = reaksi(member(e,3), :) + gaya_global(e, 7:12);
end
reaksi = (reaksi - joint(:, 11:16)) .* ~bebas;     % hanya pada DOF yang dikekang
j_tump = find(any(~bebas, 2));
status = arrayfun(@(j) status_tumpuan(bebas(j,:)), (1:nJ).', 'UniformOutput', false);

gaya_kol = {'Fx (kN)','Fy (kN)','Fz (kN)','Mx (kN.m)','My (kN.m)','Mz (kN.m)'};
f3 = '0.000';  f0 = '0';  fE = '0.000E+00;-0.000E+00;0';  fG = 'General';

% --- sheet RINGKASAN
[dmax, jdx]  = max(hypot(perpindahan(:,1), perpindahan(:,2)));
[dzmax, jdz] = max(abs(perpindahan(:,3)));
[Mmax, jM]   = max(hypot(reaksi(:,4), reaksi(:,5)));
[qmax, iq]   = max(tabel_morison(:,10));
Rtot = sum(reaksi, 1);
ringkas = {
    'DATA GELOMBANG & ARUS',                 [],          ''
    'Periode gelombang T',                   T,           's'
    'Tinggi gelombang H',                    H,           'm'
    'Kedalaman perairan d',                  d,           'm'
    'Panjang gelombang L',                   2*pi/k,      'm'
    'Bilangan gelombang k',                  k,           'rad/m'
    'Koefisien massa Cm',                    Cm,          '-'
    'Koefisien drag Cd',                     Cd,          '-'
    'Kecepatan arus permukaan U0',           U0,          'm/s'
    'Eksponen power law n',                  n_pw,        '-'
    'DATA STRUKTUR',                         [],          ''
    'Jumlah joint',                          nJ,          'buah'
    'Jumlah elemen',                         nM,          'buah'
    'Jumlah joint tumpuan',                  numel(j_tump), 'buah'
    'Jumlah DOF bebas',                      nDOF,        '-'
    'HASIL UTAMA',                           [],          ''
    sprintf('Perpindahan horizontal maks. (Joint %d)', jdx), 1000*dmax,  'mm'
    sprintf('Perpindahan vertikal maks. (Joint %d)', jdz),   1000*dzmax, 'mm'
    'Total reaksi arah X',                   Rtot(1),     'kN'
    'Total reaksi arah Y',                   Rtot(2),     'kN'
    'Total reaksi arah Z',                   Rtot(3),     'kN'
    sprintf('Momen tumpuan maks. (Joint %d)', jM),            Mmax, 'kN.m'
    sprintf('Beban Morison normal maks. (Elemen %d)', ceil(iq/2)), qmax, 'kN/m'};
angka = cellfun(@(v) isnumeric(v) && ~isempty(v), ringkas(:,2));
ringkas(angka, 2) = cellfun(@(v) round(v, 5, 'significant'), ringkas(angka, 2), 'UniformOutput', false);

lembar = buat_lembar('Ringkasan', 'RINGKASAN ANALISIS STRUKTUR', ...
    sprintf('Beban gelombang Airy + arus (Morison), fase t = %g s', t_fase), {}, ...
    {'Parameter','Nilai','Satuan'}, ringkas, {fG, fG, fG}, ...
    'seksi', [1 11 16], 'kiri', 1);

% --- sheet PERPINDAHAN
lembar(end+1) = buat_lembar('Perpindahan', 'PERPINDAHAN JOINT', ...
    'Koordinat global; translasi dalam mm, rotasi dalam radian', ...
    {'Koordinat', 2, 4; 'Translasi', 6, 8; 'Rotasi', 9, 11}, ...
    {'Joint','x (m)','y (m)','z (m)','Tumpuan','dx (mm)','dy (mm)','dz (mm)', ...
     'rx (rad)','ry (rad)','rz (rad)'}, ...
    [num2cell([(1:nJ).', XYZ]), status, ...
     num2cell([1000*perpindahan(:,1:3), perpindahan(:,4:6)])], ...
    [{f0, '0.00', '0.00', '0.00', fG}, repmat({f3}, 1, 3), repmat({fE}, 1, 3)]);

% --- sheet REAKSI TUMPUAN
lembar(end+1) = buat_lembar('Reaksi Tumpuan', 'REAKSI TUMPUAN', ...
    'Gaya dari tumpuan ke struktur, arah sumbu global', {}, ...
    [{'Joint','Tumpuan'}, gaya_kol], ...
    [num2cell(j_tump), status(j_tump), num2cell(reaksi(j_tump, :));
     {'TOTAL', ''}, num2cell(Rtot)], ...
    [{f0, fG}, repmat({f3}, 1, 6)], 'total', true);

% --- sheet GAYA UJUNG ELEMEN (lokal & global)
kol_gaya = [{'Elemen','Joint 1','Joint 2'}, gaya_kol, gaya_kol];
grup_gaya = {'Ujung 1', 4, 9; 'Ujung 2', 10, 15};
fmt_gaya  = [repmat({f0}, 1, 3), repmat({f3}, 1, 12)];
lembar(end+1) = buat_lembar('Gaya Ujung Lokal', 'GAYA UJUNG ELEMEN - SUMBU LOKAL', ...
    'Gaya yang bekerja pada ujung elemen, arah sumbu lokal elemen', grup_gaya, kol_gaya, ...
    num2cell([(1:nM).', member(:, 2:3), gaya_lokal]), fmt_gaya);
lembar(end+1) = buat_lembar('Gaya Ujung Global', 'GAYA UJUNG ELEMEN - SUMBU GLOBAL', ...
    'Gaya yang bekerja pada ujung elemen, arah sumbu global', grup_gaya, kol_gaya, ...
    num2cell([(1:nM).', member(:, 2:3), gaya_global]), fmt_gaya);

% --- sheet BEBAN MORISON
jm = member(sub2ind(size(member), tabel_morison(:,1), tabel_morison(:,2) + 1));
lembar(end+1) = buat_lembar('Beban Morison', 'BEBAN MORISON PADA UJUNG ELEMEN', ...
    'q = beban per satuan panjang (global); q normal = resultan tegak lurus batang', {}, ...
    {'Elemen','Ujung','Joint','z (m)','u (m/s)','ay (m/s^2)','u arus (m/s)', ...
     'qX (kN/m)','qY (kN/m)','qZ (kN/m)','q normal (kN/m)'}, ...
    num2cell([tabel_morison(:,1:2), jm, tabel_morison(:,3:10)]), ...
    [repmat({f0}, 1, 3), {'0.00'}, repmat({f3}, 1, 7)]);

tulis_excel(file_excel, lembar);
fprintf('Hasil disimpan di %s\n', file_excel);

%% ========================================================================
%  FUNGSI-FUNGSI
%  ========================================================================

function k = bilangan_gelombang(T, h, g)
% Relasi dispersi omega^2 = g*k*tanh(k*h), diselesaikan dengan Newton-Raphson
omega = 2*pi/T;
k = omega^2/g;                                  % tebakan awal (laut dalam)
for iter = 1:100
    f  = omega^2 - g*k*tanh(k*h);
    df = -g*tanh(k*h) - g*k*h*sech(k*h)^2;
    k_baru = k - f/df;
    if abs(k_baru - k) < 1e-10, k = k_baru; break; end
    k = k_baru;
end
end

function [A, I, J, G] = properti_pipa(D, t, E, nu)
% Properti penampang pipa bulat berongga
Dd = D - 2*t;
A  = pi/4  * (D^2 - Dd^2);
I  = pi/64 * (D^4 - Dd^4);
J  = pi/32 * (D^4 - Dd^4);
G  = E / (2*(1 + nu));
end

function [q, kin] = gaya_morison(P, ex, D, Cm, Cd, rho, gel, arus)
% Gaya Morison per satuan panjang (kN/m, vektor global) di titik P
% ex = vektor satuan sumbu batang (baris)
q   = zeros(1, 3);
kin = struct('u', 0, 'ax', 0, 'uc', 0);
y = P(2);  z = P(3);
if z > 0 || z < -gel.d                          % di atas MWL / di bawah dasar
    return;
end

% kinematika gelombang linier, merambat ke +Y
th  = gel.k*y - gel.omega*gel.t;
ch  = cosh(gel.k*(z + gel.d)) / sinh(gel.k*gel.d);
sh  = sinh(gel.k*(z + gel.d)) / sinh(gel.k*gel.d);
Au  = pi*gel.H/gel.T;                           % amplitudo kecepatan
Aa  = 2*pi^2*gel.H/gel.T^2;                     % amplitudo percepatan
u   = [0, Au*ch*cos(th), gel.pakai_w * Au*sh*sin(th)];
a   = [0, Aa*ch*sin(th), -gel.pakai_w * Aa*sh*cos(th)];

% arus, profil power law  Uc(z) = U0*((z+d)/d)^(1/n)
if arus.n > 0
    uc = arus.U0 * ((z + arus.d)/arus.d)^(1/arus.n);
else
    uc = arus.U0;                               % arus seragam
end
v = u + [0, uc, 0];                             % kecepatan total (gelombang + arus, searah +Y)

% komponen tegak lurus sumbu batang
vn = v - dot(v, ex)*ex;
an = a - dot(a, ex)*ex;

q = (rho*Cm*pi*D^2/4*an + 0.5*rho*Cd*D*norm(vn)*vn) / 1000;   % N/m -> kN/m
kin = struct('u', u(2), 'ax', a(2), 'uc', uc);
end

function s = buat_lembar(nama, judul, catatan, grup, header, isi, format, varargin)
% Satu sheet output.  grup  : {teks, kolom awal, kolom akhir; ...} di atas header
%                     format: format angka Excel per kolom
% Opsi: 'seksi' (baris isi yang jadi judul bagian), 'kiri' (kolom rata kiri),
%       'total' (true = baris terakhir adalah baris TOTAL)
p = inputParser;
p.addParameter('seksi', []);  p.addParameter('kiri', []);  p.addParameter('total', false);
p.parse(varargin{:});
s = struct('nama',nama, 'judul',judul, 'catatan',catatan, 'grup',{grup}, ...
           'header',{header}, 'isi',{isi}, 'format',{format}, ...
           'seksi',p.Results.seksi, 'kiri',p.Results.kiri, 'total',p.Results.total);
end

function tulis_excel(file, lembar)
% Tulis semua sheet: baris 1 judul, baris 2 catatan, (baris grup), header, isi.
% Tampilan dirapikan lewat Excel (ActiveX); tanpa Excel tabel tetap tertulis.
for s = lembar
    rh = 4 + ~isempty(s.grup);                  % baris header
    C  = cell(rh + size(s.isi, 1), numel(s.header));
    C{1,1} = s.judul;  C{2,1} = s.catatan;
    for g = 1:size(s.grup, 1), C{rh-1, s.grup{g,2}} = s.grup{g,1}; end
    C(rh, :)       = s.header;
    C(rh+1:end, :) = s.isi;
    writecell(C, file, 'Sheet', s.nama);
end

try
    xl = actxserver('Excel.Application');
catch
    warning('Excel tidak ditemukan: tabel ditulis tanpa format tampilan.');
    return;
end
xl.DisplayAlerts = false;
warna = @(r, g, b) r + 256*g + 65536*b;         % format warna Excel (BGR)
biru_tua = warna(31, 78, 121);   biru_muda = warna(221, 235, 247);
biru_grup = warna(189, 215, 238); abu = warna(242, 242, 242);
kuning = warna(255, 242, 204);    garis = warna(166, 166, 166);
TENGAH = -4108;  KIRI = -4131;  TEPI_ATAS = 8;  GARIS_GANDA = -4119;
try
    wb = xl.Workbooks.Open(fullfile(pwd, file));
    for s = lembar
        ws = wb.Worksheets.Item(s.nama);
        nK = numel(s.header);  nB = size(s.isi, 1);
        rh = 4 + ~isempty(s.grup);  rA = rh + nB;
        rg = @(r1, c1, r2, c2) ws.Range(sprintf('%s%d:%s%d', kolom(c1), r1, kolom(c2), r2));

        ws.Cells.Font.Name = 'Calibri';  ws.Cells.Font.Size = 11;
        r = ws.Range('A1');  r.Font.Size = 14;  r.Font.Bold = true;  r.Font.Color = biru_tua;
        r = ws.Range('A2');  r.Font.Italic = true;  r.Font.Color = warna(89, 89, 89);

        for g = 1:size(s.grup, 1)
            r = rg(rh-1, s.grup{g,2}, rh-1, s.grup{g,3});
            r.Merge();  r.HorizontalAlignment = TENGAH;  r.Font.Bold = true;
            r.Interior.Color = biru_grup;  r.Borders.LineStyle = 1;  r.Borders.Color = garis;
        end

        r = rg(rh, 1, rh, nK);
        r.Font.Bold = true;  r.Font.Color = warna(255, 255, 255);  r.Interior.Color = biru_tua;
        r.HorizontalAlignment = TENGAH;  r.VerticalAlignment = TENGAH;  r.RowHeight = 22;

        if nB > 0
            r = rg(rh+1, 1, rA, nK);  r.HorizontalAlignment = TENGAH;
            for c = 1:nK, r = rg(rh+1, c, rA, c);  r.NumberFormat = s.format{c}; end
            for c = s.kiri, r = rg(rh+1, c, rA, c);  r.HorizontalAlignment = KIRI;  r.IndentLevel = 1; end
            for b = rh+2:2:rA, r = rg(b, 1, b, nK);  r.Interior.Color = abu; end
            for b = rh + s.seksi
                r = rg(b, 1, b, nK);  r.Interior.Color = biru_muda;  r.Font.Bold = true;
                r = rg(b, 1, b, 1);   r.HorizontalAlignment = KIRI;  r.IndentLevel = 0;
            end
            if s.total
                r = rg(rA, 1, rA, nK);  r.Font.Bold = true;  r.Interior.Color = kuning;
            end
        end
        r = rg(rh, 1, rA, nK);  r.Borders.LineStyle = 1;  r.Borders.Color = garis;
        if s.total && nB > 0
            r = rg(rA, 1, rA, nK);  tepi = r.Borders.Item(TEPI_ATAS);  tepi.LineStyle = GARIS_GANDA;
        end

        % lebar kolom: autofit dari header s.d. isi (judul & catatan tidak ikut)
        r = rg(rh - ~isempty(s.grup), 1, rA, nK);  kc = r.Columns;  kc.AutoFit();
        for c = 1:nK
            r = rg(1, c, 1, c);
            r.ColumnWidth = max(r.ColumnWidth + 2, 10);
        end

        ws.Activate;
        xl.ActiveWindow.DisplayGridlines = false;
        xl.ActiveWindow.FreezePanes = false;
        r = ws.Range(sprintf('A%d', rh + 1));  r.Select();
        xl.ActiveWindow.FreezePanes = true;
        r = ws.Range('A1');  r.Select();
    end
    % hapus sheet bawaan yang tidak terpakai (mis. "Sheet1")
    for i = wb.Worksheets.Count:-1:1
        ws = wb.Worksheets.Item(i);
        if ~any(strcmp(ws.Name, {lembar.nama})), ws.Delete(); end
    end
    ws = wb.Worksheets.Item(1);  ws.Activate;
    wb.Save();  wb.Close(false);
catch ME
    warning('Gagal merapikan tampilan Excel: %s', ME.message);
    try, wb.Close(false); catch, end
end
xl.Quit;  delete(xl);
end

function s = kolom(n)
% Nomor kolom -> huruf kolom Excel (1 -> A, 27 -> AA)
s = '';
while n > 0
    m = mod(n - 1, 26);
    s = [char(65 + m) s]; %#ok<AGROW>
    n = (n - 1 - m) / 26;
end
end

function f0 = fef_trapesium(L, q1, q2, arah)
% Gaya ujung jepit (gaya dari tumpuan ke elemen) akibat beban trapesium
% q1 di ujung 1, q2 di ujung 2, POSITIF searah + sumbu lokal Y atau Z
V1 = L/20   * (7*q1 + 3*q2);
V2 = L/20   * (3*q1 + 7*q2);
M1 = L^2/60 * (3*q1 + 2*q2);
M2 = L^2/60 * (2*q1 + 3*q2);
f0 = zeros(12, 1);
switch upper(arah)
    case 'Y'   % DOF: Fy1, Mz1, Fy2, Mz2
        f0([2 6 8 12]) = [-V1; -M1; -V2;  M2];
    case 'Z'   % DOF: Fz1, My1, Fz2, My2  (tanda momen-y berlawanan dgn momen-z)
        f0([3 5 9 11]) = [-V1;  M1; -V2; -M2];
end
end

function ke = matriks_kekakuan(A, E, G, J, I, L)
% Matriks kekakuan lokal elemen balok-ruang 12x12 (Iy = Iz = I)
a  = E*A/L;    tq = G*J/L;
b1 = 12*E*I/L^3;  b2 = 6*E*I/L^2;  b3 = 4*E*I/L;  b4 = 2*E*I/L;
ke = [ a   0    0   0   0    0  -a   0    0   0   0    0
       0   b1   0   0   0    b2  0  -b1   0   0   0    b2
       0   0    b1  0  -b2   0   0   0   -b1  0  -b2   0
       0   0    0   tq  0    0   0   0    0  -tq  0    0
       0   0   -b2  0   b3   0   0   0    b2  0   b4   0
       0   b2   0   0   0    b3  0  -b2   0   0   0    b4
      -a   0    0   0   0    0   a   0    0   0   0    0
       0  -b1   0   0   0   -b2  0   b1   0   0   0   -b2
       0   0   -b1  0   b2   0   0   0    b1  0   b2   0
       0   0    0  -tq  0    0   0   0    0   tq  0    0
       0   0   -b2  0   b4   0   0   0    b2  0   b3   0
       0   b2   0   0   0    b4  0  -b2   0   0   0    b3 ];
end

function [T, R] = matriks_transformasi(Pi, Pj)
% R : baris = sumbu lokal x, y, z dalam koordinat global  (v_lokal = R*v_global)
% T : 12x12 = blkdiag(R,R,R,R)                           (d_lokal = T*d_global)
v = Pj(:).' - Pi(:).';
L = norm(v);
if L <= eps, error('Elemen panjangnya nol.'); end
xl = v / L;

ref = [0 0 1];                                  % acuan: sumbu Z global
if abs(dot(xl, ref)) > 0.9999                   % batang vertikal
    ref = [0 1 0];
end
yl = cross(ref, xl);  yl = yl / norm(yl);
zl = cross(xl, yl);

R = [xl; yl; zl];
T = blkdiag(R, R, R, R);
end

function st = status_tumpuan(f)
% Label tumpuan dari 6 flag DOF (true = bebas): dx dy dz rx ry rz
lbl = {'jepit','bebas'};
if all(f),      st = 'bebas semua';
elseif ~any(f), st = 'JEPIT (fixed)';
else,           st = strjoin(lbl(f + 1), ' ');
end
end

function tampilkan_struktur(joint, member)
% Menampilkan tabel joint & elemen di Command Window
fprintf('\n================ DATA JOINT ================\n');
fprintf('%4s %9s %9s %9s   %-30s\n', 'No', 'x (m)', 'y (m)', 'z (m)', 'Tumpuan (dx dy dz rx ry rz)');
for j = 1:size(joint, 1)
    st = status_tumpuan(joint(j, 5:10) ~= 0);
    fprintf('%4d %9.2f %9.2f %9.2f   %-30s\n', j, joint(j, 2:4), st);
end

fprintf('\n=================================== DATA ELEMEN ===================================\n');
fprintf('%4s %4s %4s %8s %6s  %-20s %-22s %-22s\n', 'No', 'J1', 'J2', 'L (m)', 'D (m)', ...
        'Orientasi', 'y lokal (global)', 'z lokal (global)');
for e = 1:size(member, 1)
    P1 = joint(member(e,2), 2:4);  P2 = joint(member(e,3), 2:4);
    [~, R] = matriks_transformasi(P1, P2);
    fprintf('%4d %4d %4d %8.2f %6.2f  %-20s %-22s %-22s\n', e, member(e,2), member(e,3), ...
            norm(P2-P1), member(e,4), orientasi(R(1,:)), vek2str(R(2,:)), vek2str(R(3,:)));
end
fprintf(['Catatan: beban merata POSITIF searah + sumbu lokal. Kolom "y/z lokal" menunjukkan\n' ...
         'arah sumbu lokal itu dalam koordinat global, mis. [0 0 1] = ke atas (+Z global).\n']);
end

function s = orientasi(ex)
% Label orientasi batang dari vektor sumbunya
tol = 1e-6;  nol = abs(ex) < tol;
if     nol(1) && nol(2), s = 'vertikal';
elseif nol(2) && nol(3), s = 'horizontal arah X';
elseif nol(1) && nol(3), s = 'horizontal arah Y';
elseif nol(3),           s = 'horizontal (XY)';
elseif nol(1),           s = 'miring bidang YZ';
elseif nol(2),           s = 'miring bidang XZ';
else,                    s = 'diagonal ruang';
end
end

function s = vek2str(v)
v(abs(v) < 1e-10) = 0;
s = sprintf('[%5.2f %5.2f %5.2f]', v);
end

function plot_struktur(XYZ, member)
% Gambar struktur dengan nomor joint (hitam) dan nomor elemen (biru)
figure(1); clf; hold on; grid on; axis equal;
for e = 1:size(member, 1)
    P = XYZ(member(e, 2:3), :);
    plot3(P(:,1), P(:,2), P(:,3), '-b', 'LineWidth', 2);
    text(mean(P(:,1)), mean(P(:,2)), mean(P(:,3)), sprintf('  E%d', e), ...
         'Color', 'b', 'FontWeight', 'bold');
end
plot3(XYZ(:,1), XYZ(:,2), XYZ(:,3), 'ko', 'MarkerFaceColor', 'k');
for j = 1:size(XYZ, 1)
    text(XYZ(j,1), XYZ(j,2), XYZ(j,3), sprintf('  J%d', j), 'Color', 'k');
end
hold off; view(52.5, 30);
xlabel('X (m)'); ylabel('Y (m)  \rightarrow arah gelombang'); zlabel('Z (m)');
title('Struktur Anda (J = joint, E = elemen)');
drawnow;
end
