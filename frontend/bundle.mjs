import { build } from "esbuild";
import { transformFileAsync } from "@babel/core";
import linker from "@angular/compiler-cli/linker/babel";
await build({
  entryPoints: ["build/main.js"],
  bundle: true,
  minify: true,
  outfile: "dist/app.js",
  define: { ngDevMode: "false" },
  plugins: [
    {
      name: "link-angular",
      setup(builder) {
        builder.onLoad(
          { filter: /[/\\]@angular[/\\].*\.mjs$/ },
          async ({ path }) => ({
            contents: (
              await transformFileAsync(path, {
                plugins: [linker],
                babelrc: false,
                configFile: false,
                compact: true,
              })
            ).code,
            loader: "js",
          }),
        );
      },
    },
  ],
});
