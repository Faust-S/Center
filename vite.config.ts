import {defineConfig} from 'vite';
export default defineConfig({
  clearScreen:false,
  server:{host:'127.0.0.1',port:1420,strictPort:true},
  esbuild:{legalComments:'eof'},
  build:{target:'es2022',minify:'esbuild',cssMinify:'esbuild',sourcemap:false}
});
