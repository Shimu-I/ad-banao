/* The model is a file: importing it with ?url gives its address. */
declare module "*.onnx?url" {
  const address: string;
  export default address;
}
