import {defineConfig} from "vite";
import {resolve} from "node:path";
import original from "../../vite.config";
export default defineConfig({
 ...original,base:"/",build:{outDir:"native-input-probe-dist",emptyOutDir:true,sourcemap:false,
 rollupOptions:{input:resolve(__dirname,"index.html")}}
});
