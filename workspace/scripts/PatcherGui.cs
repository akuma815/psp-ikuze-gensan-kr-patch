using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Security.Cryptography;
using System.Threading.Tasks;
using System.Windows.Forms;

namespace IkuzeGensanKrPatcher
{
    public class PatcherForm : Form
    {
        private const string ExpectedOrigSha256 = "7997291EC677FFC1B2E77871B0533373989C7E7CBD20FF8CA2BDD0681E81E6C7";
        private const long ExpectedOrigSize = 237273088L;
        private const string ExpectedOutSha256 = "8A8799F04BC8B306E2AC4BC3CFB77A63DCFFEB39118EE534D2D0711661653E23";
        private const string PatchRelPath = @"data\ikuze_gensan_kr_v1.0.xdelta";
        private const string XdeltaRelPath = @"data\xdelta3.exe";

        private Panel dropPanel;
        private Label lblDropHint;
        private Label lblFilePath;
        private Label lblStatus;
        private Label lblHashDetail;
        private ProgressBar progressBar;
        private Button btnBrowse;
        private Button btnPatch;

        private string selectedIsoPath = null;
        private bool isBusy = false;

        public PatcherForm()
        {
            Text = "가자! 겐씨 ~석양의 목수 이야기~ 한글 패치 v1.0";
            Size = new Size(560, 410);
            FormBorderStyle = FormBorderStyle.FixedSingle;
            MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            BackColor = Color.FromArgb(248, 245, 240);
            Font = new Font("Malgun Gothic", 9.5f, FontStyle.Regular);
            AllowDrop = true;
            DragEnter += OnDragEnter;
            DragDrop += OnDragDrop;

            // Top sunset header banner
            var headerPanel = new Panel
            {
                Dock = DockStyle.Top,
                Height = 68,
                BackColor = Color.FromArgb(46, 36, 56),
                Padding = new Padding(18, 10, 18, 10)
            };
            var lblTitle = new Label
            {
                Text = "가자! 겐씨 ~석양의 목수 이야기~ 한글 패치 v1.0",
                ForeColor = Color.FromArgb(255, 215, 110),
                Font = new Font("Malgun Gothic", 12.5f, FontStyle.Bold),
                AutoSize = true,
                Location = new Point(18, 12)
            };
            var lblSub = new Label
            {
                Text = "PSP (ULJS-00141 v1.01) 한국어 비공식 팬 번역 패처",
                ForeColor = Color.FromArgb(215, 210, 225),
                Font = new Font("Malgun Gothic", 8.8f),
                AutoSize = true,
                Location = new Point(19, 39)
            };
            headerPanel.Controls.Add(lblTitle);
            headerPanel.Controls.Add(lblSub);
            Controls.Add(headerPanel);

            // Drag & drop panel
            dropPanel = new Panel
            {
                Location = new Point(22, 86),
                Size = new Size(500, 115),
                BackColor = Color.White,
                AllowDrop = true
            };
            dropPanel.Paint += (s, e) =>
            {
                using (var pen = new Pen(Color.FromArgb(210, 145, 75), 2))
                {
                    pen.DashStyle = System.Drawing.Drawing2D.DashStyle.Dash;
                    e.Graphics.DrawRectangle(pen, 2, 2, dropPanel.Width - 5, dropPanel.Height - 5);
                }
            };
            dropPanel.DragEnter += OnDragEnter;
            dropPanel.DragDrop += OnDragDrop;

            lblDropHint = new Label
            {
                Text = "여기에 원본 ISO 파일을 드래그 앤 드롭하세요\r\n(또는 아래 [ISO 파일 선택] 버튼을 눌러 선택)",
                ForeColor = Color.FromArgb(110, 88, 68),
                Font = new Font("Malgun Gothic", 10.5f, FontStyle.Bold),
                TextAlign = ContentAlignment.MiddleCenter,
                Dock = DockStyle.Fill
            };
            lblDropHint.Click += (s, e) => BrowseIso();
            dropPanel.Controls.Add(lblDropHint);
            Controls.Add(dropPanel);

            // Selected file path
            lblFilePath = new Label
            {
                Text = "선택된 파일: (없음)",
                Location = new Point(22, 212),
                Size = new Size(500, 20),
                ForeColor = Color.FromArgb(70, 70, 75),
                AutoEllipsis = true
            };
            Controls.Add(lblFilePath);

            // Verification status
            lblStatus = new Label
            {
                Text = "원본 ISO 파일을 넣어 주세요.",
                Location = new Point(22, 236),
                Size = new Size(500, 24),
                Font = new Font("Malgun Gothic", 10f, FontStyle.Bold),
                ForeColor = Color.FromArgb(90, 90, 95)
            };
            Controls.Add(lblStatus);

            lblHashDetail = new Label
            {
                Text = "지원 원본: ULJS-00141 v1.01 (237,273,088 bytes)",
                Location = new Point(22, 262),
                Size = new Size(500, 32),
                Font = new Font("Consolas", 8.2f),
                ForeColor = Color.FromArgb(120, 120, 125)
            };
            Controls.Add(lblHashDetail);

            // Progress bar
            progressBar = new ProgressBar
            {
                Location = new Point(22, 298),
                Size = new Size(500, 16),
                Style = ProgressBarStyle.Continuous,
                Visible = false
            };
            Controls.Add(progressBar);

            // Buttons
            btnBrowse = new Button
            {
                Text = "ISO 파일 선택...",
                Location = new Point(22, 324),
                Size = new Size(155, 38),
                BackColor = Color.White,
                FlatStyle = FlatStyle.Flat,
                Font = new Font("Malgun Gothic", 9.5f, FontStyle.Bold),
                Cursor = Cursors.Hand
            };
            btnBrowse.FlatAppearance.BorderColor = Color.FromArgb(180, 175, 170);
            btnBrowse.Click += (s, e) => BrowseIso();
            Controls.Add(btnBrowse);

            btnPatch = new Button
            {
                Text = "한글 패치 적용",
                Location = new Point(190, 324),
                Size = new Size(332, 38),
                BackColor = Color.FromArgb(220, 98, 36),
                ForeColor = Color.White,
                FlatStyle = FlatStyle.Flat,
                Font = new Font("Malgun Gothic", 10.5f, FontStyle.Bold),
                Enabled = false,
                Cursor = Cursors.Hand
            };
            btnPatch.FlatAppearance.BorderSize = 0;
            btnPatch.Click += async (s, e) => await ApplyPatchAsync();
            Controls.Add(btnPatch);
        }

        private void OnDragEnter(object sender, DragEventArgs e)
        {
            if (!isBusy && e.Data.GetDataPresent(DataFormats.FileDrop))
                e.Effect = DragDropEffects.Copy;
            else
                e.Effect = DragDropEffects.None;
        }

        private async void OnDragDrop(object sender, DragEventArgs e)
        {
            if (isBusy) return;
            var files = (string[])e.Data.GetData(DataFormats.FileDrop);
            if (files != null && files.Length > 0)
                await VerifyIsoAsync(files[0]);
        }

        private async void BrowseIso()
        {
            if (isBusy) return;
            using (var dlg = new OpenFileDialog())
            {
                dlg.Title = "원본 PSP ISO 파일 선택";
                dlg.Filter = "PSP ISO 파일 (*.iso)|*.iso|모든 파일 (*.*)|*.*";
                if (dlg.ShowDialog(this) == DialogResult.OK)
                    await VerifyIsoAsync(dlg.FileName);
            }
        }

        private void SetBusy(bool busy, string statusText = null)
        {
            isBusy = busy;
            btnBrowse.Enabled = !busy;
            if (busy) btnPatch.Enabled = false;
            progressBar.Visible = busy;
            progressBar.Style = busy ? ProgressBarStyle.Marquee : ProgressBarStyle.Continuous;
            if (statusText != null)
            {
                lblStatus.Text = statusText;
                lblStatus.ForeColor = Color.FromArgb(40, 95, 165);
            }
        }

        private static string ComputeSha256(string path)
        {
            using (var sha = SHA256.Create())
            using (var fs = File.OpenRead(path))
            {
                var hash = sha.ComputeHash(fs);
                return BitConverter.ToString(hash).Replace("-", "").ToUpperInvariant();
            }
        }

        private async Task VerifyIsoAsync(string path)
        {
            selectedIsoPath = null;
            lblFilePath.Text = "선택된 파일: " + path;

            if (!File.Exists(path))
            {
                lblStatus.Text = "✖ 파일을 찾을 수 없습니다.";
                lblStatus.ForeColor = Color.Firebrick;
                btnPatch.Enabled = false;
                return;
            }

            SetBusy(true, "원본 ISO 무결성(SHA-256) 확인 중...");
            lblHashDetail.Text = "파일 크기 및 해시를 계산하고 있습니다...";

            try
            {
                var fi = new FileInfo(path);
                long size = fi.Length;
                string sha = await Task.Run(() => ComputeSha256(path));

                SetBusy(false);
                if (size == ExpectedOrigSize && sha == ExpectedOrigSha256)
                {
                    selectedIsoPath = path;
                    lblStatus.Text = "✔ 원본 ISO 확인 완료! 패치를 적용할 수 있습니다.";
                    lblStatus.ForeColor = Color.FromArgb(24, 132, 62);
                    lblHashDetail.Text = string.Format("SHA-256: {0}\r\n크기: {1:N0} bytes (ULJS-00141 v1.01 일치)", sha, size);
                    lblDropHint.Text = "✔ 원본 ISO 확인 완료\r\n[한글 패치 적용] 버튼을 눌러주세요!";
                    lblDropHint.ForeColor = Color.FromArgb(24, 132, 62);
                    btnPatch.Enabled = true;
                }
                else
                {
                    lblStatus.Text = "✖ 원본 ISO가 일치하지 않습니다!";
                    lblStatus.ForeColor = Color.Firebrick;
                    lblHashDetail.Text = string.Format("현재: {0} ({1:N0} B)\r\n필요: {2} ({3:N0} B)",
                        sha.Substring(0, 24) + "...", size,
                        ExpectedOrigSha256.Substring(0, 24) + "...", ExpectedOrigSize);
                    lblDropHint.Text = "✖ 지원하지 않는 ISO 파일입니다.\r\n올바른 원본 ISO (ULJS-00141 v1.01)를 넣어 주세요.";
                    lblDropHint.ForeColor = Color.Firebrick;
                    btnPatch.Enabled = false;
                }
            }
            catch (Exception ex)
            {
                SetBusy(false);
                lblStatus.Text = "✖ 파일 확인 중 오류가 발생했습니다.";
                lblStatus.ForeColor = Color.Firebrick;
                lblHashDetail.Text = ex.Message;
                btnPatch.Enabled = false;
            }
        }

        private async Task ApplyPatchAsync()
        {
            if (isBusy || string.IsNullOrEmpty(selectedIsoPath)) return;

            string baseDir = AppDomain.CurrentDomain.BaseDirectory;
            string patchPath = Path.Combine(baseDir, PatchRelPath);
            string xdeltaPath = Path.Combine(baseDir, XdeltaRelPath);

            if (!File.Exists(patchPath) || !File.Exists(xdeltaPath))
            {
                MessageBox.Show(this,
                    "패치 필수 파일이 누락되었습니다.\r\ndata 폴더의 xdelta3.exe와 ikuze_gensan_kr_v1.0.xdelta 파일이 함께 있는지 확인해 주세요.",
                    "파일 누락", MessageBoxButtons.OK, MessageBoxIcon.Error);
                return;
            }

            string outDir = Path.GetDirectoryName(selectedIsoPath);
            string outName = Path.GetFileNameWithoutExtension(selectedIsoPath) + " [한글패치 v1.0].iso";
            string outPath = Path.Combine(outDir, outName);

            SetBusy(true, "한글 패치를 적용하고 있습니다... (약 10~20초 소요)");
            lblHashDetail.Text = "출력 파일: " + outPath;

            try
            {
                string errOut = await Task.Run(() =>
                {
                    var psi = new ProcessStartInfo
                    {
                        FileName = xdeltaPath,
                        Arguments = string.Format("-f -d -s \"{0}\" \"{1}\" \"{2}\"", selectedIsoPath, patchPath, outPath),
                        UseShellExecute = false,
                        CreateNoWindow = true,
                        RedirectStandardError = true,
                        RedirectStandardOutput = true
                    };
                    using (var proc = Process.Start(psi))
                    {
                        string stderr = proc.StandardError.ReadToEnd();
                        proc.WaitForExit();
                        return proc.ExitCode == 0 ? null : ("xdelta3 오류 (" + proc.ExitCode + "): " + stderr);
                    }
                });

                if (errOut != null)
                    throw new InvalidOperationException(errOut);

                lblStatus.Text = "패치 완료! 생성된 ISO 무결성 검증 중...";
                string outSha = await Task.Run(() => ComputeSha256(outPath));
                SetBusy(false);

                if (outSha == ExpectedOutSha256)
                {
                    lblStatus.Text = "✔ 한글 패치 적용 및 무결성 검증 완료!";
                    lblStatus.ForeColor = Color.FromArgb(24, 132, 62);
                    lblHashDetail.Text = "생성 완료: " + outName + "\r\nSHA-256: " + outSha;
                    btnPatch.Enabled = true;

                    var res = MessageBox.Show(this,
                        "한글 패치가 성공적으로 완료되었습니다!\r\n\r\n생성된 파일:\r\n" + outPath + "\r\n\r\n저장된 폴더를 열까요?",
                        "패치 완료 (v1.0)", MessageBoxButtons.YesNo, MessageBoxIcon.Information);
                    if (res == DialogResult.Yes)
                        Process.Start("explorer.exe", "/select,\"" + outPath + "\"");
                }
                else
                {
                    lblStatus.Text = "⚠ 패치 후 해시가 예상값과 다릅니다.";
                    lblStatus.ForeColor = Color.DarkOrange;
                    lblHashDetail.Text = "출력 SHA-256: " + outSha;
                    btnPatch.Enabled = true;
                }
            }
            catch (Exception ex)
            {
                SetBusy(false);
                lblStatus.Text = "✖ 패치 적용 실패";
                lblStatus.ForeColor = Color.Firebrick;
                lblHashDetail.Text = ex.Message;
                btnPatch.Enabled = true;
                MessageBox.Show(this, "패치 적용 중 오류가 발생했습니다:\r\n" + ex.Message,
                    "오류", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }

        [STAThread]
        public static void Main()
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new PatcherForm());
        }
    }
}
