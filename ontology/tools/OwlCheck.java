import java.io.File;
import java.util.Map;
import java.util.TreeMap;

import org.semanticweb.HermiT.Reasoner;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.io.RDFXMLOntologyFormat;
import org.semanticweb.owlapi.model.AxiomType;
import org.semanticweb.owlapi.model.IRI;
import org.semanticweb.owlapi.model.OWLOntology;
import org.semanticweb.owlapi.model.OWLOntologyManager;
import org.semanticweb.owlapi.profiles.OWL2DLProfile;
import org.semanticweb.owlapi.profiles.OWLProfileReport;
import org.semanticweb.owlapi.profiles.OWLProfileViolation;

/**
 * Independent check of the ontology with the OWL API, the Java library on which
 * Protege is built.  It (1) parses the RDF/XML file, (2) counts axioms by type,
 * (3) tests membership of the OWL 2 DL profile, (4) asks HermiT for consistency
 * and (5) optionally writes the ontology back out with the OWL API serialiser,
 * which is what Protege does when the file is saved.
 *
 * usage: java -cp HermiT.jar:. OwlCheck input.owl [roundtrip-output.owl]
 */
public class OwlCheck {
    public static void main(String[] args) throws Exception {
        OWLOntologyManager manager = OWLManager.createOWLOntologyManager();
        long t0 = System.currentTimeMillis();
        OWLOntology onto = manager.loadOntologyFromOntologyDocument(new File(args[0]));
        long t1 = System.currentTimeMillis();
        System.out.println("ontology_iri=" + onto.getOntologyID().getOntologyIRI());
        System.out.println("parse_ms=" + (t1 - t0));
        System.out.println("axioms_total=" + onto.getAxiomCount());
        System.out.println("axioms_logical=" + onto.getLogicalAxiomCount());
        System.out.println("classes=" + onto.getClassesInSignature().size());
        System.out.println("object_properties=" + onto.getObjectPropertiesInSignature().size());
        System.out.println("data_properties=" + onto.getDataPropertiesInSignature().size());
        System.out.println("individuals=" + onto.getIndividualsInSignature().size());

        Map<String, Integer> byType = new TreeMap<String, Integer>();
        for (AxiomType<?> type : AxiomType.AXIOM_TYPES) {
            int n = onto.getAxiomCount(type);
            if (n > 0) byType.put(type.getName(), n);
        }
        for (Map.Entry<String, Integer> e : byType.entrySet()) {
            System.out.println("axiom." + e.getKey() + "=" + e.getValue());
        }

        OWLProfileReport report = new OWL2DLProfile().checkOntology(onto);
        System.out.println("owl2dl_in_profile=" + report.isInProfile());
        System.out.println("owl2dl_violations=" + report.getViolations().size());
        int shown = 0;
        for (OWLProfileViolation v : report.getViolations()) {
            if (shown++ < 15) System.out.println("violation: " + v);
        }

        long t2 = System.currentTimeMillis();
        Reasoner hermit = new Reasoner(onto);
        boolean consistent = hermit.isConsistent();
        long t3 = System.currentTimeMillis();
        System.out.println("hermit_consistent=" + consistent);
        System.out.println("hermit_consistency_ms=" + (t3 - t2));

        if (args.length > 1) {
            manager.saveOntology(onto, new RDFXMLOntologyFormat(), IRI.create(new File(args[1]).toURI()));
            System.out.println("roundtrip_written=" + args[1]);
        }
    }
}
