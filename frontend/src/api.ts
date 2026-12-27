import { Injectable } from "@angular/core";
@Injectable({ providedIn: "root" })
export class Api {
  csrf = "";
  async call(path: string, body?: unknown) {
    const response = await fetch(
      "/api/" + path,
      body
        ? {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-CSRF": this.csrf,
            },
            body: JSON.stringify(body),
          }
        : {},
    );
    const result = await response.json().catch(() => ({}));
    if (!response.ok)
      throw Error(
        result.error || "No se pudo realizar la operación. Recarga la página.",
      );
    if (result.csrf) this.csrf = result.csrf;
    return result;
  }
}
