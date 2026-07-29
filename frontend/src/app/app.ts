import { CommonModule } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { Component, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './app.html',
  styleUrl: './app.scss'
})
export class App {
  protected readonly title = signal('Meeting Action Assistant');
  protected transcript = '';
  protected readonly loading = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly result = signal<any | null>(null);

  constructor(private readonly http: HttpClient) {}

  protected analyze(): void {
    const text = this.transcript.trim();
    if (!text) {
      this.error.set('Please paste a meeting transcript first.');
      return;
    }

    this.loading.set(true);
    this.error.set(null);
    this.http.post<any>('http://localhost:8000/analyze', { transcript: text }).subscribe({
      next: (response) => {
        this.result.set(response);
        this.loading.set(false);
      },
      error: () => {
        this.error.set('Unable to reach the backend. Confirm the Python service is running on port 8000.');
        this.loading.set(false);
      }
    });
  }

  protected exportJson(): void {
    this.download('meeting-output.json', JSON.stringify(this.result(), null, 2), 'application/json');
  }

  protected exportCsv(): void {
    const rows = this.result()?.action_items ?? [];
    const header = 'title,assignee,due_date,notes\n';
    const body = rows
      .map((item: any) => [item.title, item.assignee ?? '', item.due_date ?? '', item.notes ?? ''].join(','))
      .join('\n');
    this.download('meeting-output.csv', `${header}${body}`, 'text/csv');
  }

  private download(fileName: string, content: string, mimeType: string): void {
    const blob = new Blob([content], { type: mimeType });
    const url = window.URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = fileName;
    anchor.click();
    window.URL.revokeObjectURL(url);
  }
}
