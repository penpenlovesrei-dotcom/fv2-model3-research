// Force le desassemblage d'une plage et y cree une fonction.
//
// POURQUOI. Importe en binaire brut, Ghidra ne desassemble que ce qu'il devine
// -- environ un tiers de 1ST_READ.BIN. La routine de mise a jour du decor
// d'entrainement, 0x8C048878, tombe dans le reste : memory_disassemble saute a
// l'instruction definie suivante (0x8C048BE0) et functions_create refuse, parce
// que les octets ne sont pas du code pour lui. C'est le meme obstacle que
// FV2DCNommer.java contourne pour les chargeurs.
//
// CE QU'IL FAUT Y LIRE. A la manche 2, sur Dreamcast, le cylindre du decor n'est
// pas seulement translate dans l'autre sens : il est oblique, plongeant vers la
// droite, il tourne sur lui-meme et il remonte. Les notes disent que la liste de
// dessin de 0x8C048968 a 0x8C048B24 empile, translate d'une constante du pool
// 0x8C048B84, TOURNE, dessine, depile -- mais les rotations n'ont jamais ete
// decodees. C'est ce trou-la qu'on vient combler.
//
// @category FV2
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.address.AddressSet;
import ghidra.program.model.listing.Function;
import ghidra.app.cmd.disassemble.DisassembleCommand;

public class FV2DCForcer extends GhidraScript
{
	@Override
	public void run() throws Exception
	{
		// La routine du decor d'entrainement, de son prologue a son rts.
		final long debut = 0x8C048878L, fin = 0x8C048B72L;
		Address a = toAddr(debut), z = toAddr(fin);

		// On efface d'abord ce qui occupe la plage : une donnee definie empeche
		// le desassemblage, et c'est le cas ici.
		clearListing(toAddr(debut), toAddr(fin));

		AddressSet plage = new AddressSet(a, z);
		DisassembleCommand cmd = new DisassembleCommand(plage, null, true);
		boolean ok = cmd.applyTo(currentProgram, monitor);
		println("desassemblage de " + a + " a " + z + " : " + (ok ? "fait" : "refuse"));

		Function f = getFunctionAt(a);
		if (f == null) f = createFunction(a, "decor_TEST_maj");
		println("fonction : " + (f == null ? "NON creee" : f.getName() + " " + f.getBody()));
	}
}
