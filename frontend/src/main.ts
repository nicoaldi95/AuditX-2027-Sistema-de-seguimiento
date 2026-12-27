import {
  Component,
  ChangeDetectorRef,
  inject,
  provideZonelessChangeDetection,
  ElementRef,
  ViewChild,
} from "@angular/core";
import { bootstrapApplication } from "@angular/platform-browser";
import { CommonModule } from "@angular/common";
import { FormsModule } from "@angular/forms";
import Chart from "chart.js/auto";
import { Api } from "./api";
const day = 86400000;
const iso = (t: number) => new Date(t).toISOString().slice(0, 10);
@Component({
  selector: "audit-root",
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: "./dashboard.html",
})
class Dashboard {
  cd = inject(ChangeDetectorRef);
  api = inject(Api);
  user: any;
  data: any;
  p: any;
  busy = false;
  error = "";
  message = "";
  password = "";
  name = "";
  dark = localStorage.getItem("dark") === "1";
  compact = false;
  page = "Resumen";
  pages = [
    "Resumen",
    "Fases",
    "Paquetes",
    "Actividades",
    "Cronograma",
    "Bitácora",
    "GitHub",
    "Informes",
  ];
  group = "";
  row: any = {};
  reason = "";
  publish = false;
  query = "";
  pack = "";
  filter = "";
  board = false;
  drag: any;
  github: any;
  chart?: Chart;
  today = iso(Date.now());
  from = iso(Date.now() - 6 * day);
  to = this.today;
  scale = 30;
  @ViewChild("modal") modal!: ElementRef<HTMLDialogElement>;
  async ngOnInit() {
    await this.run(async () => {
      this.user = (await this.api.call("session")).user;
      if (this.user) await this.load();
    });
  }
  async run(fn: () => Promise<void>) {
    this.error = "";
    this.message = "";
    this.busy = true;
    try {
      await fn();
    } catch (e: any) {
      this.error = e.message;
    } finally {
      this.busy = false;
      this.cd.detectChanges();
    }
  }
  sign(out = false) {
    this.run(async () => {
      this.user = (
        await this.api.call(out ? "logout" : "login", {
          name: this.name,
          password: this.password,
        })
      ).user;
      this.password = "";
      this.data = this.p = this.github = null;
      this.page = "Resumen";
      this.query = this.pack = this.filter = "";
      this.row = {};
      this.board = false;
      if (this.user) await this.load();
    });
  }
  async load(next?: any) {
    this.data = next || (await this.api.call("project"));
    this.p = this.data.project;
    this.draw();
  }
  draw() {
    setTimeout(() => {
      this.chart?.destroy();
      const canvas = document.querySelector<HTMLCanvasElement>("#chart");
      if (canvas && this.p)
        this.chart = new Chart(canvas, {
          type: "bar",
          data: {
            labels: this.p.phases.map((r: any) => r.name),
            datasets: [
              {
                label: "Avance %",
                backgroundColor: "#0aa692",
                borderRadius: 5,
                data: this.p.phases.map((r: any) => r.pct),
              },
              {
                label: "Plan %",
                backgroundColor: "#8eafdf",
                borderRadius: 5,
                data: this.p.phases.map((r: any) => r.planned),
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: { y: { max: 100, beginAtZero: true } },
          },
        });
    }, 0);
  }
  refresh() {
    this.run(() => this.load());
  }
  theme() {
    this.dark = !this.dark;
    localStorage.setItem("dark", this.dark ? "1" : "0");
  }
  go(page: string) {
    this.page = page;
    this.query = this.filter = this.pack = this.message = this.error = "";
    window.scrollTo(0, 0);
    this.draw();
    if (page === "GitHub")
      this.run(async () => {
        this.github = await this.api.call("github");
      });
  }
  get admin() {
    return this.user?.admin;
  }
  find(g: string, id: string) {
    return this.p[g].find((r: any) => r.id === id);
  }
  get current() {
    return this.find("packages", this.p.package);
  }
  get phase() {
    return this.find("phases", this.p.phase);
  }
  tasks(state = "") {
    return this.p.tasks.filter(
      (r: any) =>
        (!this.pack || r.package === this.pack) &&
        (!state || r.state === state) &&
        (!this.filter || r.state === this.filter) &&
        [r.name, r.owner, r.kind]
          .join(" ")
          .toLowerCase()
          .includes(this.query.toLowerCase()),
    );
  }
  count(state: string) {
    return this.p.tasks.filter(
      (r: any) => r.state === state && r.kind !== "Enlace",
    ).length;
  }
  openPack(id: string) {
    this.go("Actividades");
    this.pack = id;
  }
  edit(g: string, r?: any) {
    this.group = g;
    this.error = this.reason = "";
    this.publish = false;
    this.row = r
      ? { ...r }
      : {
          name: "",
          hours: 1,
          state: "Pendiente",
          level: "Sin verificar",
          kind: "Funcionalidad",
          phase: this.p.phase,
          package: this.pack || this.p.package,
          enabled: true,
          admin: false,
        };
    if (g === "journal")
      this.row.phase = this.find("packages", this.row.package)?.phase;
    this.modal.nativeElement.showModal();
  }
  drop(state: string) {
    if (this.admin && this.drag) {
      this.edit("tasks", this.drag);
      this.row.state = state;
      this.drag = null;
    }
  }
  save(remove = false) {
    if (remove && !confirm("¿Eliminar este registro?")) return;
    this.run(async () => {
      const result = await this.api.call(
        this.group === "users" ? "users" : "change",
        this.group === "users"
          ? this.row
          : {
              revision: this.data.revision,
              group: this.group,
              row: this.row,
              reason: this.reason,
              public: this.publish,
              remove,
            },
      );
      this.modal.nativeElement.close();
      this.row = {};
      await this.load(result);
      this.message = "Cambios guardados";
    });
  }
  days(a: string, b: string) {
    return a && b
      ? Math.max(0, Math.round((Date.parse(b) - Date.parse(a)) / day))
      : null;
  }
  get gantt() {
    return [
      ...this.p.phases,
      ...this.p.packages,
      ...this.p.milestones,
      ...this.p.tasks.filter(
        (r: any) => r.start || r.end || r.actual || r.finish,
      ),
    ];
  }
  get origin() {
    return Math.min(
      ...[
        this.today,
        this.p.start,
        ...this.gantt.flatMap((r) => [r.start, r.actual]),
      ]
        .filter(Boolean)
        .map(Date.parse),
    );
  }
  get ticks() {
    const max = Math.max(
      ...[
        this.today,
        this.p.end,
        ...this.gantt.flatMap((r) => [r.end, r.finish, r.actual, r.start]),
      ]
        .filter(Boolean)
        .map(Date.parse),
    );
    return Array.from(
      {
        length: Math.min(
          1000,
          Math.ceil((max - this.origin) / day / this.scale) + 1,
        ),
      },
      (_, i) => iso(this.origin + i * this.scale * day),
    );
  }
  pos(date: string) {
    return (((Date.parse(date) - this.origin) / day) * 110) / this.scale;
  }
  span(a: string, b: string) {
    return Math.max(5, this.pos(b || a) - this.pos(a) + 110 / this.scale);
  }
  dependency(id: string) {
    return (
      this.gantt.find((r) => r.id === id)?.name || this.find("tasks", id)?.name
    );
  }
  get projection() {
    if (!this.p.start || !this.p.pct || this.p.start >= this.today) return null;
    return iso(
      Date.parse(this.p.start) +
        day *
          Math.ceil(
            ((this.days(this.p.start, this.today) || 0) * 100) / this.p.pct,
          ),
    );
  }
  get report() {
    return "/api/report/";
  }
  preset(n: number) {
    this.from = iso(Date.now() - (n - 1) * day);
    this.to = this.today;
  }
}
bootstrapApplication(Dashboard, {
  providers: [provideZonelessChangeDetection()],
});
