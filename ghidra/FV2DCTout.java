// Desassemble tout ce qui reste de 1ST_READ.BIN, par tranches, sans rien effacer.
//
// POURQUOI. Importe en binaire brut, Ghidra n'a ni point d'entree ni symboles :
// il ne desassemble que ce qu'il atteint par le flot, soit environ un tiers du
// fichier. Le reste est atteint par adresse calculee, ou par un `bsr` dont le
// deplacement de 12 bits ne laisse aucune adresse en memoire. Resultat :
// `memory_disassemble` saute a l'instruction definie suivante, et
// `functions_create` echoue avec « Function body must contain the entrypoint »
// -- il n'y a pas d'instruction a l'entree. C'est ce qui a bloque la lecture de
// decor_TEST_maj, puis celle du poseur d'angles.
//
// CE QUE CE SCRIPT FAIT, et ce qu'il ne fait PAS. Il applique un
// DisassembleCommand sur chaque tranche encore indefinie. Il n'appelle PAS
// clearListing : ce qui est deja defini -- code, donnees, bassins litteraux
// typees -- reste en place. Une tranche qui tombe sur des donnees produira du
// faux code, c'est le prix ; mais elle n'ecrasera rien de ce qui a ete etabli.
//
// Un tiers de code pour deux tiers de donnees : il FAUT s'attendre a du bruit,
// et ne jamais conclure d'une suite d'instructions isolee. Ce script ouvre
// l'acces, il ne valide rien.
//
// @category FV2
import ghidra.app.script.GhidraScript;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.program.model.address.Address;
import ghidra.program.model.address.AddressSet;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.Listing;
import ghidra.program.model.mem.MemoryBlock;

public class FV2DCTout extends GhidraScript
{
	@Override
	public void run() throws Exception
	{
		Listing l = currentProgram.getListing();
		long avant = compte(l);
		println("instructions avant : " + avant);

		for (MemoryBlock b : currentProgram.getMemory().getBlocks()) {
			if (!b.isExecute() && !b.isInitialized()) continue;
			long d = b.getStart().getOffset(), f = b.getEnd().getOffset();
			println("bloc " + b.getName() + " " + b.getStart() + " - " + b.getEnd());
			final long PAS = 0x4000;   // 16 Kio par tranche : assez gros pour avancer,
			                           // assez petit pour qu'un echec ne coute pas tout
			for (long a = d; a < f; a += PAS) {
				if (monitor.isCancelled()) return;
				long z = Math.min(a + PAS - 1, f);
				AddressSet s = new AddressSet(toAddr(a), toAddr(z));
				// On ne demande QUE ce qui n'est pas deja une instruction : le reste
				// est soit deja lu, soit une donnee qu'on ne veut pas ecraser.
				AddressSet libre = new AddressSet();
				for (long p = a; p <= z; p += 2) {
					Address ad = toAddr(p);
					if (l.getInstructionAt(ad) == null && l.getDefinedDataAt(ad) == null)
						libre.add(ad);
				}
				if (libre.isEmpty()) continue;
				DisassembleCommand cmd = new DisassembleCommand(libre, null, true);
				cmd.applyTo(currentProgram, monitor);
			}
		}
		long apres = compte(l);
		println("instructions apres : " + apres + "   (+" + (apres - avant) + ")");
	}

	private long compte(Listing l)
	{
		long n = 0;
		for (Instruction i = l.getInstructions(true).hasNext() ? l.getInstructions(true).next() : null;
		     i != null; i = i.getNext()) {
			n++;
			if (n > 5000000) break;
		}
		return n;
	}
}
